# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Emailing colleagues the join link: Settings → Organisation → Invite. Admins only.

An invite is a letter and a reminder, not a key. The link in it is the one every member can copy
(`sketch.join`), and it lets in only somebody who proves an address at the domain. The row is
there so the admin sees who has not joined, and goes when the address does
(`sketch.organisation.confirm`).

Sketch writes the whole email. An admin chooses the addresses, at their own domain, and nothing
else. Their name is in it only when it reads as a name (`_inviter`), so nobody can make Sketch
send words or a link of theirs.
"""

import re
import unicodedata

import frappe
from frappe import _
from frappe.utils import now_datetime

from sketch import organisation, organisation_people, personal_email, sharing, sign_in, throttle

INVITE = organisation.INVITE

#: What became of each address: `send` answers with one of these.
SENT = "sent"
MEMBER = "member"
INVITED = "invited"
REMOVED = "removed"
LIMIT = "limit"
FAILED = "failed"

#: Addresses in one go.
MAX_AT_ONCE = 20
DAY = 24 * 60 * 60
#: Emails to one address, whoever sends them: the first and two reminders.
PER_ADDRESS_DAY = 3
PER_ADMIN_DAY = 100
PER_ORGANISATION_DAY = 200

#: Longer than this, or in more words, is a message and not a name.
MAX_NAME = 40
MAX_NAME_WORDS = 4


@frappe.whitelist(methods=["POST"])
def send(emails: list[str]) -> dict:
	"""Email the join link to each address. Returns `{results: [{email, outcome}], invited}`.

	An address that is a member, invited already or removed is skipped, and the rest are sent.
	One at another domain refuses the whole call: the field says so before anything is sent.
	"""
	user, domain = organisation_people.require_admin()
	if len(emails) > MAX_AT_ONCE:
		frappe.throw(_("Invite {0} people at a time.").format(MAX_AT_ONCE), frappe.ValidationError)

	wanted = list(dict.fromkeys(_address(domain, one) for one in emails))
	if not wanted:
		frappe.throw(_("Enter an email address."), frappe.ValidationError)

	results, down = [], False
	for email in wanted:
		outcome = _standing(email) or (FAILED if down else _deliver(user, domain, email))
		# The mail server did not answer, so the rest would only wait for it one after another.
		down = down or outcome == FAILED
		results.append({"email": email, "outcome": outcome})
	return {"results": results, "invited": organisation_people.invited()}


@frappe.whitelist(methods=["POST"])
def resend(email: str) -> dict:
	"""Email a waiting address again. Returns `{outcome, invited}`."""
	user, domain = organisation_people.require_admin()
	email = _address(domain, email)
	outcome = _standing(email)
	if outcome == INVITED:
		outcome = _deliver(user, domain, email)
	elif not outcome:
		frappe.throw(_("That invite was cancelled."), frappe.DoesNotExistError)
	return {"outcome": outcome, "invited": organisation_people.invited()}


@frappe.whitelist(methods=["POST"])
def cancel(email: str) -> dict:
	"""Forget the invite. The link in the email goes on working, as it does for any colleague."""
	_user, domain = organisation_people.require_admin()
	frappe.db.delete(INVITE, {"email": _address(domain, email), "domain": domain})
	return {"invited": organisation_people.invited()}


def _address(domain: str, typed: str) -> str:
	email = sign_in.clean_email(typed)
	if personal_email.domain_of(email) != domain:
		frappe.throw(
			_("Only @{0} emails can join. Invite others to a prototype instead.").format(domain),
			frappe.ValidationError,
		)
	return email


def _standing(email: str) -> str:
	"""Why this address needs no email, or ""."""
	standing = organisation.standing(email)
	if standing:
		return MEMBER if standing == organisation.ACTIVE else REMOVED
	return INVITED if frappe.db.exists(INVITE, email) else ""


def _deliver(user: str, domain: str, email: str) -> str:
	"""Send one email and keep its row. Nothing is listed as invited that did not go out."""
	if not (
		throttle.allow(f"organisation-invite-to|{email}", PER_ADDRESS_DAY, DAY)
		and throttle.allow(f"organisation-invite-by|{user}", PER_ADMIN_DAY, DAY)
		and throttle.allow(f"organisation-invite-at|{domain}", PER_ORGANISATION_DAY, DAY)
	):
		return LIMIT

	name = organisation.name_of(domain)
	try:
		sign_in.send_now(
			email,
			subject=_("Join {0} on Sketch").format(name),
			template="sketch_organisation_invite",
			args={
				"heading": _("Join {0} on Sketch").format(name),
				"detail": _(
					"{0} invited you. Open the prototypes your colleagues share, and share your own."
				).format(_inviter(user, domain)),
				"button": _("Join {0}").format(name),
				"link": organisation_people.join_link(domain),
				"foot": _("Sign in with {0}. Didn't expect this? Ignore this email.").format(email),
			},
		)
	except Exception:
		# Core's own words, "Invalid Outgoing Mail Server", are for the site's admin: they stay on the Email Queue row.
		frappe.clear_messages()
		# Nobody was mailed, so the address keeps its tries for when mail works again.
		throttle.give_back(f"organisation-invite-to|{email}", DAY)
		return FAILED

	sent = {"invited_by": user, "sent_on": now_datetime()}
	frappe.get_doc({"doctype": INVITE, "email": email, "domain": domain, **sent}).insert(
		ignore_permissions=True, ignore_if_duplicate=True
	)
	frappe.db.set_value(INVITE, email, sent)
	# It cannot be unsent, so a failure further down the list must not forget it.
	frappe.db.commit()
	return SENT


def _inviter(user: str, domain: str) -> str:
	"""Who invites, as the email names them: "Ana Rao (ana@acme.com)", or the address alone.

	A name is the person's own to write, and mail apps turn "win.example" into a link. So one
	that holds anything but letters, spaces and a name's own marks is left out.
	"""
	work = min(organisation.addresses_at(domain, user))
	name = " ".join(sharing.person(user)["full_name"].split())
	return f"{name} ({work})" if _is_name(name) else work


def _is_name(text: str) -> bool:
	if not text or len(text) > MAX_NAME or len(text.split()) > MAX_NAME_WORDS:
		return False
	# A full stop only ends a word, as in "J. Rao": inside one it makes a web address.
	if re.search(r"\.\S", text):
		return False
	return all(unicodedata.category(one)[0] in "LM" or one in " .'’-" for one in text)  # noqa: RUF001
