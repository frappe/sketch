# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The username step at /welcome: a new account picks its username, name and photo once.

Every account a person makes for themselves (GitHub, Google or an email code) is
stamped `sketch_needs_welcome` when it is inserted (`mark_signup`). Until they
finish the step, `sketch/www/sketch.py` and the Viewer send them to /welcome.
Accounts made before this existed hold 0 and never see it.

The username they get at signup is a placeholder (`sketch.oauth_hooks`). While
the flag is on it may still change (`sketch.user_hooks.validate_username`);
after `finish` it is fixed for good, because it is in every public link.
"""

import itertools

import frappe
from frappe import _

from sketch import oauth_hooks, profile
from sketch.user_hooks import (
	USERNAME_MAX_LENGTH,
	USERNAME_MIN_LENGTH,
	USERNAME_PATTERN,
	is_named,
	is_taken,
	normalise,
	username_from_email,
)

FIELD = "sketch_needs_welcome"
PATH = "/welcome"
#: My prototypes.
HOME = "/"

#: How many other usernames a taken or invalid one is offered.
SUGGESTIONS = 3


def mark_signup(doc, method=None) -> None:
	"""`User.before_insert`: an account a visitor made for themselves still has the username step ahead.

	The OAuth callback and `sketch.sign_in.verify_code` both run as Guest. A
	System Manager adding a user in Desk does not, and that user never sees /welcome.
	"""
	if frappe.session.user == "Guest":
		doc.set(FIELD, 1)


def pending(user: str) -> bool:
	if not user or user == "Guest":
		return False
	return bool(frappe.db.get_value("User", user, FIELD))


def landing(user: str) -> str:
	"""Where a person goes right after signing in."""
	return PATH if pending(user) else HOME


def prefill(user: str) -> dict:
	"""What /welcome opens with: the GitHub login, or the email's local part, plus the account's name and photo.

	An email-code account has no name of its own (its first name is the local part,
	because core needs one), so its name starts empty.
	"""
	row = frappe.db.get_value("User", user, ["email", "full_name", "user_image"], as_dict=True)
	github_login = frappe.db.get_value(
		"User Social Login", {"parent": user, "parenttype": "User", "provider": "github"}, "username"
	)
	username = oauth_hooks.derive_username(github_login) if github_login else username_from_email(row.email)
	# Core gives every User a "frappe" row (`User.validate`), so only another provider counts.
	has_provider = frappe.db.exists(
		"User Social Login", {"parent": user, "parenttype": "User", "provider": ("!=", "frappe")}
	)
	full_name = (row.full_name or "").strip() if has_provider else ""

	return {
		"username": username,
		"full_name": full_name,
		"user_image": row.user_image or "",
		**check(user, username, full_name),
	}


def check(user: str, value: str | None, full_name: str = "") -> dict:
	"""Whether `user` can take this username, in words the page shows, with others to try when not."""
	value = normalise(value)
	if not is_valid(value):
		message = _("Use 3–30 lowercase letters, numbers or hyphens, starting with a letter.")  # noqa: RUF001
		return {"available": False, "message": message, "suggestions": suggest(user, value, full_name)}

	if is_taken(value, exclude=user):
		message = _("{0} is taken").format(value)
		return {"available": False, "message": message, "suggestions": suggest(user, value, full_name)}

	return {"available": True, "message": _("{0} is available").format(value), "suggestions": []}


def finish(user: str, username: str, full_name: str, user_image: str | None) -> dict:
	"""Save the step and clear the flag. Returns where to go next.

	`user_image` is the photo to keep: the one the account holds now (a new
	upload already went through `sketch.api.upload_profile_photo`), or empty for none.
	"""
	if not pending(user):
		return {"redirect": HOME}

	from sketch import variant_folders

	value = normalise(username)
	result = check(user, value)
	if not result["available"]:
		frappe.throw(result["message"], frappe.ValidationError)

	doc = frappe.get_doc("User", user, for_update=True)
	if value != doc.username and frappe.db.exists("Sketch Prototype", {"owner": user}):
		frappe.throw(_("You already have prototypes, so your username can't change."), frappe.ValidationError)
	if value != doc.username and (is_named(doc.username) or variant_folders.holding(doc.username)):
		# Their words and variants would be shown as the next person's who takes the name.
		frappe.throw(
			_("A prototype already names you {0}, so your username can't change.").format(doc.username),
			frappe.ValidationError,
		)

	image = (user_image or "").strip()
	if image and image != doc.user_image:
		frappe.throw(_("That photo can't be used. Upload it again."), frappe.ValidationError)

	doc.update(
		{
			"first_name": profile.clean_name(full_name),
			"middle_name": None,
			"last_name": None,
			"username": value,
			"user_image": image or None,
			FIELD: 0,
		}
	)
	doc.flags.ignore_permissions = True
	try:
		doc.save()
	except frappe.DuplicateEntryError:
		# Someone took it between the check above and this save.
		frappe.throw(_("{0} is taken").format(value), frappe.ValidationError)

	if not image:
		profile._delete_uploads(user)
	return {"redirect": HOME}


def is_valid(value: str) -> bool:
	return USERNAME_MIN_LENGTH <= len(value) <= USERNAME_MAX_LENGTH and bool(USERNAME_PATTERN.match(value))


def suggest(user: str, value: str, full_name: str) -> list[str]:
	"""Up to three free usernames: from the name first, then the typed one cleaned, then with -2, -3 and so on.

	`username_from_email` cleans any text to the username rules, not only an email.
	"""
	base = username_from_email(value) if value else ""
	named = username_from_email(full_name) if full_name.strip() else ""
	stem = base or named or username_from_email(frappe.db.get_value("User", user, "email"))
	counted = (oauth_hooks.with_suffix(stem, f"-{n}") for n in range(2, oauth_hooks.MAX_COLLISION_TRIES))

	found = []
	for candidate in itertools.chain((named, named.replace("-", ""), stem), counted):
		if candidate and candidate != value and candidate not in found and is_valid(candidate):
			if not is_taken(candidate, exclude=user):
				found.append(candidate)
		if len(found) == SUGGESTIONS:
			break
	return found
