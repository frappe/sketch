# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A person's organisation: the domain of an email address they have proved is theirs.

It works for any company with nothing to set up. Two people are in the same organisation
when each has a confirmed address at exactly the same domain, so `sub.acme.com` is not
`acme.com`. A free or personal provider is never one (`sketch.personal_email`).

An address is confirmed in two ways only: a code Sketch sent to it came back
(`sketch.sign_in`, `sketch.work_email`), or GitHub says it is verified when a person signs
in with it (`sketch.github_sign_in`). `User.email` alone proves nothing, because Desk can
write any address there. Each confirmed address is one `Sketch Confirmed Email` row, and
only this module writes them. One at a personal provider is kept too: it opens what that
address was invited to (`sketch.email_invites`) and counts for nothing else. Which providers
are personal is asked each time a row is read, so a change to that list needs no data change.
"""

import frappe
from frappe.utils import EMAIL_MATCH_PATTERN

from sketch import personal_email

CONFIRMED = "Sketch Confirmed Email"
USER = "User"

#: How an address was confirmed: a code from Sketch, or GitHub.
CODE = "Code"
GITHUB = "GitHub"


def of(user: str) -> dict | None:
	"""`{"email", "domain"}`: the organisation this person shares with, or None.

	Someone may have confirmed several addresses. One they typed a code for is a choice they
	made here, so it comes first, then the one they sign in with, then the newest.
	"""
	rows = _rows({"user": user})
	if not rows:
		return None

	rows.sort(key=lambda row: (row.source == CODE, row.name == user, row.creation, row.name), reverse=True)
	return {"email": rows[0].name, "domain": personal_email.domain_of(rows[0].name)}


def includes(domain: str | None, user: str) -> bool:
	"""Has this person confirmed an address at exactly `domain`? Any of theirs counts."""
	return user != "Guest" and user in members(domain, [user])


def members(domain: str | None, users: list[str]) -> set[str]:
	"""Of `users`, who has confirmed an address at exactly `domain`."""
	if not domain or not users:
		return set()

	return {
		row.user for row in _rows({"user": ["in", users]}) if personal_email.domain_of(row.name) == domain
	}


def is_plain(email: str) -> bool:
	"""True for an address the database can only match with itself, capitals aside.

	The database takes some letters for each other (U+017F for "s", "é" for "e") and reads past a
	space at the end and control characters. An address with any of those is never looked up.
	"""
	return email.isascii() and bool(EMAIL_MATCH_PATTERN.fullmatch(email))


def account_of(email: str) -> str | None:
	"""The account `email` signs in to: the one with that address, else the one that confirmed it as a work email."""
	if not is_plain(email):
		return None

	account = frappe.db.get_value(USER, {"email": email}, "name")
	if account or personal_email.is_personal(email):
		return account
	return frappe.db.get_value(CONFIRMED, email, "user")


def addresses(user: str) -> set[str]:
	"""Every address this person has proved is theirs, personal ones too."""
	if not user or user == "Guest":
		return set()

	return set(frappe.get_all(CONFIRMED, filters={"user": user}, pluck="name", limit_page_length=0))


def confirm(user: str, email: str, source: str) -> bool:
	"""Record that `email` is this person's. The caller has the proof.

	False when it is another account's, or personal: that is nobody's organisation. A code
	outranks a provider's word, so it replaces the source.
	"""
	email = email.lower()
	if not is_plain(email) or account_of(email) not in (None, user):
		return False
	if personal_email.is_personal(email):
		_keep_personal(user, email, source)
		return False

	held = frappe.db.get_value(CONFIRMED, email, ["user", "source"], as_dict=True)
	if held and (held.user != user or held.source == source or source != CODE):
		return held.user == user
	if held:
		frappe.db.set_value(CONFIRMED, email, "source", source)
		return True

	frappe.get_doc({"doctype": CONFIRMED, "email": email, "user": user, "source": source}).insert(
		ignore_permissions=True, ignore_if_duplicate=True
	)
	# Two accounts may confirm one address at the same moment. The row says who was first.
	return frappe.db.get_value(CONFIRMED, email, "user", for_update=True) == user


def _keep_personal(user: str, email: str, source: str) -> None:
	"""The account that signs in with the address has it. With none, the first person to prove it does."""
	held = frappe.db.get_value(CONFIRMED, email, "user")
	if not held:
		frappe.get_doc({"doctype": CONFIRMED, "email": email, "user": user, "source": source}).insert(
			ignore_permissions=True, ignore_if_duplicate=True
		)
	elif held != user and account_of(email) == user:
		frappe.db.set_value(CONFIRMED, email, {"user": user, "source": source})


def forget(user: str) -> None:
	"""Remove every address this person confirmed. Their account is going."""
	frappe.db.delete(CONFIRMED, {"user": user})


def _rows(filters: dict) -> list:
	"""The confirmed work addresses."""
	rows = frappe.get_all(
		CONFIRMED, filters=filters, fields=["name", "user", "source", "creation"], limit_page_length=0
	)
	return [row for row in rows if not personal_email.is_personal(row.name)]
