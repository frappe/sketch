# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The join link, `/join/<domain>`: the way into an organisation that anybody can be sent.

It carries no secret and grants nothing. Who gets in is decided by the address they prove, as
everywhere (`sketch.organisation`), so it is safe in a chat and there is nothing to reset. The
page is made from the domain alone. It says nothing about whether anyone from there uses Sketch,
and a signed-in person learns only where they stand themselves (`status`).

A Guest signs in first: `sketch/www/sketch.py` remembers the link and sends them to /login, which
is worded for it (`sketch/www/login.py`).
"""

import frappe
from frappe import _

from sketch import feed, organisation, sign_in, work_email

PREFIX = "/join/"
#: Where a member goes: what colleagues shared, or My prototypes while that is nothing.
SHARED = "/organisation"
HOME = "/"

#: Where the signed-in person stands.
MEMBER = "member"
REMOVED = "removed"
OUTSIDE = "outside"


def domain_in(path: str) -> str | None:
	"""The domain a /join path names, in lowercase, or None when no organisation can have it."""
	if not path.startswith(PREFIX):
		return None
	domain = path[len(PREFIX) :].rstrip("/").lower()
	return domain if organisation.is_domain(domain) else None


@frappe.whitelist(methods=["GET"])
def status(domain: str) -> dict:
	"""What the join page shows this person: `{state, domain, name, message, redirect}`."""
	user = sign_in.signed_in_user()
	domain = domain_in(f"{PREFIX}{domain}")
	if not domain:
		frappe.throw(_("That join link doesn't work."), frappe.DoesNotExistError)

	answer = {
		"state": OUTSIDE,
		"domain": domain,
		"name": organisation.name_of(domain),
		"message": "",
		"redirect": "",
	}
	if organisation.includes(domain, user):
		answer.update(state=MEMBER, redirect=_landing(domain, user))
	elif organisation.removed_from(domain, user):
		answer.update(state=REMOVED, message=work_email.removed_message(domain))
	return answer


def _landing(domain: str, user: str) -> str:
	# /organisation shows the one organisation the person shares with, which may be another of theirs.
	shows = (organisation.of(user) or {}).get("domain")
	return SHARED if shows == domain and feed.organisation_count(domain) else HOME
