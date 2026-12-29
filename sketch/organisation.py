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

An admin can remove somebody (`sketch.organisation_people`). `Sketch Organisation Removal` keeps
that by address and by account, and `_rows` leaves out what it names. Every question about
membership is answered through `_rows`, or in SQL through `MEMBERS`, so no caller has to know
about removals. The address stays confirmed: it still signs in to its account.
"""

import frappe
from frappe.utils import EMAIL_MATCH_PATTERN

from sketch import personal_email

CONFIRMED = "Sketch Confirmed Email"
REMOVED = "Sketch Organisation Removal"
INVITE = "Sketch Organisation Invite"
USER = "User"

#: What an address is to its organisation (`standing`).
ACTIVE = "active"
OUT = "removed"

#: The longest name a domain can have.
MAX_DOMAIN = 253

#: How an address was confirmed: a code from Sketch, or GitHub.
CODE = "Code"
GITHUB = "GitHub"

#: The confirmed addresses `m` that count at `%(domain)s`: `_rows` for one domain, in SQL. The caller's domain comes
#: from `of`, so it is never a personal provider.
_COUNTS = """substring_index(m.name, '@', -1) = %(domain)s and not exists (
	select 1 from `tabSketch Organisation Removal` r
	where r.domain = %(domain)s and (r.email = m.name or r.user = m.user))"""
#: Everyone at `%(domain)s`: their account and one address of theirs there.
MEMBERS = f"""(
	select m.user, min(m.name) as email from `tabSketch Confirmed Email` m where {_COUNTS} group by m.user)"""

#: The part before a country's own ending that is no name: the "co" of acme.co.uk.
_SHARED_ENDINGS = frozenset(("ac", "co", "com", "edu", "gov", "net", "org"))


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


def standing(email: str) -> str:
	"""ACTIVE when this address makes somebody a member, OUT when it was removed, else ""."""
	if _rows({"name": email}):
		return ACTIVE
	if frappe.db.exists(REMOVED, {"email": email}):
		return OUT
	# Confirmed and not counted: its account was removed.
	return OUT if not personal_email.is_personal(email) and frappe.db.exists(CONFIRMED, email) else ""


def removed_from(domain: str, user: str) -> bool:
	"""Was this person removed from `domain`? False for somebody who is still a member by another address."""
	if user == "Guest" or includes(domain, user):
		return False
	return bool(
		frappe.db.exists(REMOVED, {"domain": domain, "user": user})
		or any(standing(email) == OUT for email in addresses_at(domain, user))
	)


def addresses_at(domain: str, user: str) -> set[str]:
	"""Every address this person has proved at exactly `domain`, one that no longer counts too."""
	return {email for email in addresses(user) if personal_email.domain_of(email) == domain}


def is_domain(domain: str) -> bool:
	"""True for a domain that can be an organisation: well formed, in lowercase, and nobody's mail provider."""
	return (
		len(domain) <= MAX_DOMAIN
		and domain == domain.lower()
		and is_plain(f"a@{domain}")
		and not personal_email.is_personal(f"a@{domain}")
	)


def name_of(domain: str) -> str:
	"""What an organisation is called: "Frappe" for frappe.io. `frontend/src/organisationName.ts` says the same."""
	parts = domain.split(".")[:-1]
	if len(parts) > 1 and parts[-1] in _SHARED_ENDINGS:
		parts.pop()
	return " ".join(word[:1].upper() + word[1:] for word in (parts[-1] if parts else domain).split("-"))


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
	outranks GitHub's word, so it replaces the source.

	True says the address is theirs, not that it makes them a member: somebody who was removed
	stays removed (`standing`).
	"""
	email = email.lower()
	if not _record(user, email, source):
		return False

	domain = personal_email.domain_of(email)
	if standing(email) == ACTIVE:
		frappe.db.delete(INVITE, {"email": email})
	elif not includes(domain, user):
		# A new account with a removed address, or a removed account with a new address: both stay out from now on.
		remove(domain, user)
	return True


def _record(user: str, email: str, source: str) -> bool:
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


def remove(domain: str, user: str) -> None:
	"""Take this person out of `domain`, by account and by every address of theirs there."""
	emails = addresses_at(domain, user)
	# The address they sign in with may be there and not confirmed. Confirming it later must not bring them back.
	own = (frappe.db.get_value(USER, user, "email") or "").lower()
	if personal_email.domain_of(own) == domain and is_plain(own):
		emails.add(own)

	for email in sorted(emails):
		frappe.get_doc({"doctype": REMOVED, "domain": domain, "email": email, "user": user}).insert(
			ignore_permissions=True, ignore_if_duplicate=True
		)
	if emails:
		frappe.db.delete(INVITE, {"email": ["in", sorted(emails)]})


def forget(user: str) -> None:
	"""Remove every address this person confirmed. Their account is going.

	What they were removed from stays, for the address they come back with.
	"""
	for domain in frappe.get_all(REMOVED, filters={"user": user}, pluck="domain", distinct=True):
		remove(domain, user)
	frappe.db.delete(CONFIRMED, {"user": user})


def move_removals(old: str, new: str) -> None:
	"""The account was renamed, or merged into another: it stays removed under its new name."""
	for row in frappe.get_all(REMOVED, filters={"user": old}, fields=["name", "domain", "email"]):
		if frappe.db.exists(REMOVED, {"domain": row.domain, "email": row.email, "user": new}):
			frappe.db.delete(REMOVED, {"name": row.name})
		else:
			frappe.db.set_value(REMOVED, row.name, "user", new, update_modified=False)


def _rows(filters: dict) -> list:
	"""The confirmed work addresses that make somebody a member."""
	rows = frappe.get_all(
		CONFIRMED, filters=filters, fields=["name", "user", "source", "creation"], limit_page_length=0
	)
	return _without_removed([row for row in rows if not personal_email.is_personal(row.name)])


def _without_removed(rows: list) -> list:
	if not rows:
		return rows

	out = frappe.get_all(
		REMOVED,
		filters={"domain": ["in", sorted({personal_email.domain_of(row.name) for row in rows})]},
		or_filters=[
			["user", "in", sorted({row.user for row in rows})],
			["email", "in", [row.name for row in rows]],
		],
		fields=["domain", "user", "email"],
		limit_page_length=0,
	)
	users = {(one.domain, one.user.lower()) for one in out}
	emails = {one.email for one in out}
	return [
		row
		for row in rows
		if row.name not in emails and (personal_email.domain_of(row.name), row.user.lower()) not in users
	]
