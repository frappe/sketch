# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A person's organisation: the domain of an email address they have proved is theirs.

It works for any company with nothing to set up. Two people are in the same organisation
when each has a confirmed address at exactly the same domain, so `sub.acme.com` is not
`acme.com`. A free or personal provider is never one (`sketch.personal_email`).

One thing proves a work address: a code Sketch sent to it came back (`sketch.sign_in`,
`sketch.work_email`). `User.email` proves nothing, because Desk can write any address there.
GitHub's word is not enough either (`sketch.github_sign_in`): it verified the address once and
never asks again, so somebody who left a company still has it there. What GitHub names is kept
for two things: a personal address opens what it was invited to (`sketch.email_invites`), and a
work address is offered in the work email field (`unproved`). It holds the address for nobody:
whoever proves it with a code has it.

Each address is one `Sketch Confirmed Email` row, and only this module writes them. One at a
personal provider is no organisation's. Which providers are personal is asked each time a row is
read, so a change to that list needs no data change.

An admin can remove somebody (`sketch.organisation_people`). `Sketch Organisation Removal` keeps
that by mailbox (`mailbox`) and by account, and `_rows` leaves out what it names. Every question
about membership is answered through `_rows`, or in SQL through `MEMBERS`, so no caller has to
know about removals. The address stays confirmed: it still signs in to its account. A removal is
about the person, so an address that GitHub alone names for them that day counts in it. One GitHub
names later removes nobody and nothing: it made nobody a member, so there is nobody to keep out.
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
#: How long `count` keeps its answer when nobody joins or goes.
COUNT_SECONDS = 10 * 60

#: Who says the address is theirs: a code from Sketch, which proves it, or GitHub.
CODE = "Code"
GITHUB = "GitHub"

#: The confirmed addresses `m` that count at `%(domain)s`: `_rows` for one domain, in SQL. The caller's domain is one
#: they are in, so it is never a personal provider. Two `not exists`, because an `or` in one stops both indexes.
_COUNTS = f"""m.domain = %(domain)s and m.source = '{CODE}'
	and not exists (
		select 1 from `tabSketch Organisation Removal` r where r.domain = %(domain)s and r.mailbox = m.mailbox)
	and not exists (
		select 1 from `tabSketch Organisation Removal` r where r.domain = %(domain)s and r.user = m.user)"""
#: Everyone at `%(domain)s`: their account and one address of theirs there.
MEMBERS = f"""(
	select m.user, min(m.name) as email from `tabSketch Confirmed Email` m where {_COUNTS} group by m.user)"""
#: The people in the member list `w`: at `%(domain)s`, with an account `u` that can sign in.
PEOPLE = f"from `tabUser` u join {MEMBERS} w on w.user = u.name where u.enabled = 1"

#: The part before a country's own ending that is no name: the "co" of acme.co.uk.
_SHARED_ENDINGS = frozenset(("ac", "co", "com", "edu", "gov", "net", "org"))


def of(user: str) -> dict | None:
	"""`{"email", "domain"}`: the organisation this person shares with, or None."""
	rows = _by_preference(user)
	return {"email": rows[0].name, "domain": personal_email.domain_of(rows[0].name)} if rows else None


def domains_of(user: str) -> list[str]:
	"""Every organisation this person is in, the one they share with (`of`) first."""
	return list(dict.fromkeys(personal_email.domain_of(row.name) for row in _by_preference(user)))


def _by_preference(user: str) -> list:
	"""Someone may have confirmed several addresses. The one they sign in with comes first, then the newest."""
	return sorted(
		_rows({"user": user}),
		key=lambda row: (row.name == user, row.creation, row.name),
		reverse=True,
	)


def includes(domain: str | None, user: str) -> bool:
	"""Has this person confirmed an address at exactly `domain`? Any of theirs counts."""
	return user != "Guest" and user in members(domain, [user])


def members(domain: str | None, users: list[str]) -> set[str]:
	"""Of `users`, who has confirmed an address at exactly `domain`."""
	if not domain or not users:
		return set()

	return {row.user for row in _at(domain, users)}


def _at(domain: str, users: list[str] | set[str]) -> list:
	"""The addresses that make any of `users` a member of `domain`."""
	rows = _rows({"user": ["in", sorted(users)]}) if users else []
	return [row for row in rows if personal_email.domain_of(row.name) == domain]


def mailbox(email: str) -> str:
	"""The inbox an address reaches: `bob@acme.com` for `bob+anything@acme.com`.

	Google and Microsoft deliver every `+` address to the one before the `+`, so whoever reads one
	reads them all. A removal and an invite's daily limit go by this. Membership does not: it is
	given to the address that was proved.
	"""
	local, _at, domain = email.lower().rpartition("@")
	return f"{local.partition('+')[0] or local}@{domain}"


def standing(email: str) -> str:
	"""ACTIVE when an address of this mailbox makes somebody a member, OUT when it was removed, else ""."""
	if _rows({"mailbox": mailbox(email)}):
		return ACTIVE
	if frappe.db.exists(REMOVED, {"mailbox": mailbox(email)}):
		return OUT
	# Its account was removed, by another address.
	holder = frappe.db.get_value(CONFIRMED, {"name": email, "source": CODE}, "user")
	domain = personal_email.domain_of(email)
	return OUT if holder and frappe.db.exists(REMOVED, {"domain": domain, "user": holder}) else ""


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
	"""The account a code sent to `email` signs in to. For a caller who has that code, or asks what it would open.

	The one that proved the address as its work email comes first: another account may have the
	address as its login because GitHub named it. GitHub's word alone leads to no account.
	"""
	if not is_plain(email):
		return None

	proved = {"name": email, "source": CODE}
	holder = None if personal_email.is_personal(email) else frappe.db.get_value(CONFIRMED, proved, "user")
	return holder or account_with(email)


def account_with(email: str) -> str | None:
	"""The account whose own login is `email`."""
	return frappe.db.get_value(USER, {"email": email}, "name") if is_plain(email) else None


def addresses(user: str) -> set[str]:
	"""Every address this person has proved is theirs. A personal one GitHub names is among them: nobody inherits it."""
	return {row.name for row in _named(user) if row.source == CODE or personal_email.is_personal(row.name)}


def unproved(user: str) -> list[str]:
	"""The work addresses GitHub names for this person and no code has proved. They open nothing."""
	return sorted(
		row.name for row in _named(user) if row.source != CODE and not personal_email.is_personal(row.name)
	)


def _named(user: str) -> list:
	"""Every address kept for this person, whoever says it is theirs."""
	if not user or user == "Guest":
		return []

	return frappe.get_all(CONFIRMED, filters={"user": user}, fields=["name", "source"], limit_page_length=0)


def confirm(user: str, email: str, source: str) -> bool:
	"""Record that `email` is this person's. The caller has the code, or GitHub's word.

	False when it is another account's, or personal: that is nobody's organisation. A code
	outranks GitHub's word, for this person and for anybody else.

	True says the address is theirs, not that it makes them a member: GitHub's word does not, and
	somebody who was removed stays removed (`standing`).
	"""
	email = email.lower()
	if not _record(user, email, source):
		return False
	if source != CODE:
		return True

	domain = personal_email.domain_of(email)
	if removed_from(domain, user):
		# A new account with a removed address, or a removed account with a new address: both stay out from now on.
		_keep_out(domain, user)
	else:
		frappe.db.delete(INVITE, {"mailbox": mailbox(email)})
	recount(domain)
	return True


def _record(user: str, email: str, source: str) -> bool:
	if not is_plain(email):
		return False

	held = frappe.db.get_value(CONFIRMED, email, ["user", "source"], as_dict=True)
	personal = personal_email.is_personal(email)
	if held and held.source == CODE and not personal:
		return held.user == user

	account = account_with(email)
	if account not in (None, user):
		# It is another account's login, and stays theirs unless GitHub's word is all they have for it.
		if personal or source != CODE or not held or held.user != account:
			return False
	if personal:
		_keep_personal(user, email, source)
		return False

	if not held:
		_insert(user, email, source)
	# Two accounts may prove one address at the same moment. The second waits here, and reads that it was not first.
	held = frappe.db.get_value(CONFIRMED, email, ["user", "source"], as_dict=True, for_update=True)
	if not held or held.source == CODE:
		return bool(held) and held.user == user
	if held != {"user": user, "source": source}:
		frappe.db.set_value(CONFIRMED, email, {"user": user, "source": source})
	return True


def _insert(user: str, email: str, source: str) -> None:
	frappe.get_doc({"doctype": CONFIRMED, "email": email, "user": user, "source": source}).insert(
		ignore_permissions=True, ignore_if_duplicate=True
	)


def _keep_personal(user: str, email: str, source: str) -> None:
	"""The account that signs in with the address has it. With none, the first person to prove it does."""
	held = frappe.db.get_value(CONFIRMED, email, "user")
	if not held:
		_insert(user, email, source)
	elif held != user and account_with(email) == user:
		frappe.db.set_value(CONFIRMED, email, {"user": user, "source": source})


def remove(domain: str, user: str) -> None:
	"""Take this person out of `domain`, by account and by every mailbox of theirs there."""
	for one in leaving(domain, user):
		_record_removal(domain, one, _theirs(domain, one))
	recount(domain)


def leaving(domain: str, user: str) -> set[str]:
	"""Who goes when `user` is removed: they, and any other member who is one by the same mailboxes alone."""
	theirs = {mailbox(email) for email in _theirs(domain, user)}
	others = {row.user for row in _rows({"mailbox": ["in", sorted(theirs) or [""]]})}
	stay = {row.user for row in _at(domain, others) if mailbox(row.name) not in theirs}
	return {user} | (others - stay)


def let_in(domain: str, rows: list) -> None:
	"""Undo the removal that `rows` of `REMOVED` record: one person's, and nobody else's.

	Other removed people may have read an inbox of theirs, and their rows still name it. When that
	leaves this person no address that counts, those rows let go of the inbox and keep only their
	own accounts out.
	"""
	frappe.db.delete(REMOVED, {"name": ["in", [row.name for row in rows]]})
	proved = {mailbox(email) for row in rows for email in addresses_at(domain, row.user)}
	theirs = proved or {row.mailbox for row in rows if row.mailbox}
	held = {"domain": domain, "mailbox": ["in", sorted(theirs) or [""]]}
	if theirs and theirs == set(frappe.get_all(REMOVED, filters=held, pluck="mailbox")):
		frappe.db.set_value(REMOVED, held, "mailbox", "", update_modified=False)
	recount(domain)


def _keep_out(domain: str, user: str) -> None:
	"""Record what a removed person proved since. Not what GitHub names: they may never have had it."""
	_record_removal(domain, user, _theirs(domain, user) & addresses_at(domain, user))


def _theirs(domain: str, user: str) -> set[str]:
	"""The addresses at `domain` that go with this person when they are removed.

	Not a mailbox that makes a colleague a member and not them: reading a shared inbox, or an old
	address of theirs that is a colleague's now, must not take anybody out.
	"""
	member_by = {mailbox(row.name) for row in _rows({"user": user})}
	return {
		email
		for email in _known_at(domain, user)
		if mailbox(email) in member_by or not _rows({"mailbox": mailbox(email)})
	}


def _known_at(domain: str, user: str) -> set[str]:
	"""Their addresses at `domain`, and the one they sign in with: confirming it later must not bring them back."""
	own = (frappe.db.get_value(USER, user, "email") or "").lower()
	theirs = {own} if personal_email.domain_of(own) == domain and is_plain(own) else set()
	return _named_at(domain, user) | theirs


def _named_at(domain: str, user: str) -> set[str]:
	"""`addresses_at`, and the ones that GitHub alone names."""
	return {row.name for row in _named(user) if personal_email.domain_of(row.name) == domain}


def _record_removal(domain: str, user: str, emails: set[str]) -> None:
	"""One row for each mailbox, so confirming alias after alias adds nothing."""
	# The plain address first: the admin sees the one that is kept.
	for email in sorted(emails, key=lambda one: (one != mailbox(one), one)):
		row = {"domain": domain, "mailbox": mailbox(email), "user": user}
		if not frappe.db.exists(REMOVED, row):
			frappe.get_doc({"doctype": REMOVED, "email": email, **row}).insert(
				ignore_permissions=True, ignore_if_duplicate=True
			)
		frappe.db.delete(INVITE, {"mailbox": mailbox(email)})


def forget(user: str) -> None:
	"""Remove every address this person confirmed. Their account is going.

	What they were removed from stays, for the address they come back with.
	"""
	for domain in frappe.get_all(REMOVED, filters={"user": user}, pluck="domain", distinct=True):
		_keep_out(domain, user)
	for email in addresses(user):
		recount(personal_email.domain_of(email))
	frappe.db.delete(CONFIRMED, {"user": user})


def move_removals(old: str, new: str) -> None:
	"""The account was renamed, or merged into another: it stays removed under its new name."""
	for row in frappe.get_all(REMOVED, filters={"user": old}, fields=["name", "domain", "email"]):
		if frappe.db.exists(REMOVED, {"domain": row.domain, "email": row.email, "user": new}):
			frappe.db.delete(REMOVED, {"name": row.name})
		else:
			frappe.db.set_value(REMOVED, row.name, "user", new, update_modified=False)


def count(domain: str) -> int:
	"""How many people are in `domain`, disabled accounts left out.

	Every page load asks (`sketch.api.get_session`) and it reads every member, so the answer is
	kept until somebody joins or goes. Disabling an account in Desk shows once it runs out.
	"""
	found = frappe.cache.get_value(_count_key(domain), expires=True)
	if found is None:
		found = frappe.db.sql(f"select count(*) {PEOPLE}", {"domain": domain})[0][0]
		frappe.cache.set_value(_count_key(domain), found, expires_in_sec=COUNT_SECONDS)
	return found


def recount(domain: str) -> None:
	"""The members of `domain` changed. Forgotten now for this request, and after the commit for every other."""

	def forget_count() -> None:
		frappe.cache.delete_value(_count_key(domain))

	forget_count()
	frappe.db.after_commit.add(forget_count)


def _count_key(domain: str) -> str:
	return f"sketch-organisation-count|{domain}"


def _rows(filters: dict) -> list:
	"""The work addresses that make somebody a member: proved with a code, and not removed."""
	rows = frappe.get_all(
		CONFIRMED,
		filters={**filters, "source": CODE},
		fields=["name", "user", "creation"],
		limit_page_length=0,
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
			["mailbox", "in", sorted({mailbox(row.name) for row in rows})],
		],
		fields=["domain", "user", "mailbox"],
		limit_page_length=0,
	)
	users = {(one.domain, one.user.lower()) for one in out}
	mailboxes = {one.mailbox for one in out}
	return [
		row
		for row in rows
		if mailbox(row.name) not in mailboxes
		and (personal_email.domain_of(row.name), row.user.lower()) not in users
	]
