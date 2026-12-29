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
#: How long one call may spend on sending. An address whose turn has not come by then gets no email, and the answer
#: says so.
SEND_SECONDS = 15
DAY = 24 * 60 * 60
#: Emails to one inbox (`organisation.mailbox`), whoever sends them: the first and two reminders.
PER_ADDRESS_DAY = 3
PER_ADMIN_DAY = 100
PER_ORGANISATION_DAY = 200

#: Longer than this, or in more words, is a message and not a name.
MAX_NAME = 40
MAX_NAME_WORDS = 4


@frappe.whitelist(methods=["POST"])
def send(domain: str, emails: list[str]) -> dict:
	"""Email the join link to each address. Returns `{results: [{email, outcome}]}`.

	An address that is a member, invited already or removed is skipped, and the rest are sent.
	One at another domain refuses the whole call: the field says so before anything is sent.
	"""
	user = organisation_people.require_admin(domain)
	if len(emails) > MAX_AT_ONCE:
		frappe.throw(_("Up to {0} at a time.").format(MAX_AT_ONCE), frappe.ValidationError)

	wanted = list(dict.fromkeys(_address(domain, one) for one in emails))
	if not wanted:
		frappe.throw(_("Enter an email address."), frappe.ValidationError)

	results, down = [], False
	with sign_in.MailRun(SEND_SECONDS) as run:
		for email in wanted:
			down = down or run.is_over()
			outcome = _standing(email) or (FAILED if down else _deliver(user, domain, email, run))
			# The mail server did not answer, so the rest would only wait for it one after another.
			down = down or outcome == FAILED
			results.append({"email": email, "outcome": outcome})
	return {"results": results}


@frappe.whitelist(methods=["POST"])
def resend(domain: str, email: str) -> dict:
	"""Email a waiting address again. Returns `{outcome}`."""
	user = organisation_people.require_admin(domain)
	email = _address(domain, email)
	outcome = _standing(email)
	if outcome in ("", INVITED):
		if not frappe.db.exists(INVITE, email):
			frappe.throw(_("This invite was cancelled."), frappe.DoesNotExistError)
		with sign_in.MailRun(SEND_SECONDS) as run:
			outcome = _deliver(user, domain, email, run)
	return {"outcome": outcome}


@frappe.whitelist(methods=["POST"])
def cancel(domain: str, email: str) -> None:
	"""Forget the invite. The link in the email goes on working, as it does for any colleague."""
	organisation_people.require_admin(domain, held=True)
	frappe.db.delete(INVITE, {"email": _address(domain, email), "domain": domain})


def _address(domain: str, typed: str) -> str:
	email = sign_in.clean_email(typed)
	if personal_email.domain_of(email) != domain:
		frappe.throw(
			_("Only @{0} emails can join.").format(domain),
			frappe.ValidationError,
		)
	return email


def _standing(email: str) -> str:
	"""Why this inbox needs no email, or ""."""
	standing = organisation.standing(email)
	if standing:
		return MEMBER if standing == organisation.ACTIVE else REMOVED
	return INVITED if frappe.db.exists(INVITE, {"mailbox": organisation.mailbox(email)}) else ""


def _deliver(user: str, domain: str, email: str, run: sign_in.MailRun) -> str:
	"""Send one email and keep its row. Nothing is listed as invited that did not go out."""
	counted = _count(user, domain, email)
	if not counted:
		return LIMIT

	name, work = organisation.name_of(domain), min(organisation.addresses_at(domain, user))
	try:
		sign_in.send_now(
			email,
			subject=_("Join {0} on Sketch").format(name),
			template="sketch_organisation_invite",
			args={
				"heading": _("Join {0} on Sketch").format(name),
				"detail": _("{0} invited you.").format(_inviter(user, work)),
				"button": _("Join {0}").format(name),
				"link": organisation_people.join_link(domain),
				"foot": _("Didn't expect this? Ignore this email."),
			},
			run=run,
		)
	except Exception:
		# Core's own words, "Invalid Outgoing Mail Server", are for the site's admin. Without an account to send from, or
		# with a broken template, there is no Email Queue row to hold them either.
		frappe.clear_messages()
		frappe.logger("sketch").error("an organisation invite was not sent", exc_info=True)
		# Nobody was mailed, so nobody's tries are used up.
		_uncount(counted)
		return FAILED

	_list(domain, email, {"invited_by": work, "sent_on": now_datetime()})
	return SENT


def _count(user: str, domain: str, email: str) -> list[str]:
	"""The day limits this email counts towards, or [] when one of them is used up. Then it counts towards none."""
	counted = []
	for key, limit in (
		(f"organisation-invite-by|{user}", PER_ADMIN_DAY),
		(f"organisation-invite-at|{domain}", PER_ORGANISATION_DAY),
		(f"organisation-invite-to|{organisation.mailbox(email)}", PER_ADDRESS_DAY),
	):
		counted.append(key)
		if not throttle.allow(key, limit, DAY):
			_uncount(counted)
			return []
	return counted


def _uncount(keys: list[str]) -> None:
	for key in keys:
		throttle.give_back(key, DAY)


def _list(domain: str, email: str, sent: dict) -> None:
	"""Keep the row of an email that went out.

	Under the organisation's lock: two admins who invite one address at once would otherwise wait for
	each other's row until the database refuses one of them. The commit ends it, and keeps the row
	whatever happens to the rest of the list, because the email cannot be unsent.
	"""
	organisation_people.hold(domain)
	if frappe.db.exists(INVITE, email):
		frappe.db.set_value(INVITE, email, sent)
	# They may have joined, or been removed, while it was sent.
	elif not organisation.standing(email):
		frappe.get_doc({"doctype": INVITE, "email": email, "domain": domain, **sent}).insert(
			ignore_permissions=True
		)
	frappe.db.commit()


def _inviter(user: str, work: str) -> str:
	"""Who invites, as the email names them: "Ana Rao (ana@acme.com)", or the address alone.

	A name is the person's own to write, and mail apps turn "win.example" into a link. So one
	that holds anything but letters, spaces and a name's own marks is left out.
	"""
	name = " ".join(sharing.person(user)["full_name"].split())
	return f"{name} ({work})" if _is_name(name) else work


def _is_name(text: str) -> bool:
	if not text or len(text) > MAX_NAME or len(text.split()) > MAX_NAME_WORDS:
		return False
	# A full stop only ends a word, as in "J. Rao": inside one it makes a web address.
	if re.search(r"\.\S", text):
		return False
	return all(unicodedata.category(one)[0] in "LM" or one in " .'’-" for one in text)  # noqa: RUF001
