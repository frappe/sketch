# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who is in an organisation, who manages it, and taking somebody out: Settings → Organisation.

Nobody creates an organisation: it is the domain the caller confirmed a work email at
(`sketch.organisation`). Somebody may be in two, so each call names the one on their screen, and
is refused unless they are in it (`_member`), and manage it where that is needed (`require_admin`).

It starts with no admin, and while it has none any member may become it (`become_admin`). An
admin invites and removes people and shares the role. Only a member with an enabled account
counts as one (`admins`), and the last one can neither be removed nor step down, so an
organisation loses its admins only when their accounts go. Then it has none again.

Every change waits for the organisation's row (`hold`) and is decided on what is true after the
wait. Each one leaves a `Sketch Organisation Log` row. A person is named by their work address,
which every member may see. The email they sign in with is never shown.
"""

import frappe
from frappe import _
from frappe.utils import pretty_date

from sketch import email_invites, organisation, personal_email, prototype, sharing, sign_in

ORGANISATION = "Sketch Organisation"
ADMIN = "Sketch Organisation Admin"
LOG = "Sketch Organisation Log"
USER = "User"

BECAME_ADMIN = "Became admin"
MADE_ADMIN = "Made admin"
NOT_ADMIN = "No longer admin"
REMOVED = "Removed"
ADDED_BACK = "Added back"

#: How many rows a list answers with at once.
BATCH = 50
#: The most rows of one list `overview` reads again after a change, when that many were on screen.
MAX_SHOWN = 500
#: Past any list, and small enough for the database.
MAX_START = 10**9
#: Longer than any name or address worth typing whole.
MAX_QUERY = 100


# ------------------------------------------------------------------ reading


@frappe.whitelist(methods=["GET"])
def overview(
	domain: str = "",
	search: str = "",
	show_members: int = 0,
	show_invited: int = 0,
	show_removed: int = 0,
) -> dict | None:
	"""What Settings → Organisation shows, or None for somebody with no organisation.

	`domain` is the one on their screen. With none, or one they are no longer in, it is where
	Settings opens (`home`). `organisations` names each one they are in. `invited` and `removed`
	are an admin's to see, and None for anybody else. The three counts are how many rows were on
	screen, so a change does not take a long list back to its start. None is under `BATCH`.
	"""
	user = sign_in.signed_in_user()
	mine = organisation.domains_of(user)
	if not mine:
		return None

	domain = domain if domain in mine else home(user)
	managing = admins(domain)
	is_admin = user in managing
	return {
		"domain": domain,
		"name": organisation.name_of(domain),
		"organisations": [{"domain": one, "name": organisation.name_of(one)} for one in mine],
		"link": join_link(domain),
		"is_admin": is_admin,
		"admins": len(managing),
		"members": _members(domain, user, managing, search, limit=show_members),
		"invited": _invited(domain, limit=show_invited) if is_admin else None,
		"removed": _removed(domain, limit=show_removed) if is_admin else None,
	}


def home(user: str) -> str | None:
	"""The organisation Settings opens on: one this person manages, else the one they share with."""
	mine = organisation.domains_of(user)
	if len(mine) < 2:
		return mine[0] if mine else None
	return next((domain for domain in mine if user in admins(domain)), mine[0])


@frappe.whitelist(methods=["GET"])
def members(domain: str, search: str = "", start: int = 0) -> dict:
	"""One batch of the caller's colleagues: `{rows, total, everyone}`. `everyone` is the count before any search."""
	user = _member(domain)
	return _members(domain, user, admins(domain), search, start)


@frappe.whitelist(methods=["GET"])
def invited(domain: str, start: int = 0) -> dict:
	"""One batch of the invites nobody has used yet. Admins only."""
	require_admin(domain)
	return _invited(domain, start)


@frappe.whitelist(methods=["GET"])
def removed(domain: str, start: int = 0) -> dict:
	"""One batch of the people taken out, newest first. Admins only."""
	require_admin(domain)
	return _removed(domain, start)


def _within(value: int, least: int, most: int) -> int:
	return min(max(int(value or 0), least), most)


def join_link(domain: str) -> str:
	return f"{prototype.site_url()}/join/{domain}"


def active(domain: str, users: list[str]) -> set[str]:
	"""Of `users`, the members of `domain` whose account is enabled."""
	here = organisation.members(domain, users)
	if not here:
		return set()
	return set(frappe.get_all(USER, filters={"name": ["in", sorted(here)], "enabled": 1}, pluck="name"))


def admins(domain: str) -> list[str]:
	"""Who manages `domain` now. A row for somebody removed or disabled counts for nothing."""
	users = frappe.get_all(
		ADMIN, filters={"parenttype": ORGANISATION, "parent": domain}, pluck="user", order_by="idx asc"
	)
	here = active(domain, users)
	return [user for user in users if user in here]


def _members(
	domain: str, user: str, managing: list[str], search: str = "", start: int = 0, limit: int = 0
) -> dict:
	"""Admins first, then by name."""
	words = (search or "").strip().lower()[:MAX_QUERY]
	values = {
		"domain": domain,
		# An empty list is no valid SQL.
		"admins": managing or [""],
		"start": _within(start, 0, MAX_START),
		"limit": _within(limit, BATCH, MAX_SHOWN),
		"like": "%" + sharing.escape_like(words) + "%",
	}
	# The domain is everybody's, so only a search with an "@" in it reads that far.
	address = "w.email" if "@" in words else "substring_index(w.email, '@', 1)"
	found = (
		f"and (u.full_name like %(like)s or u.username like %(like)s or {address} like %(like)s)"
		if words
		else ""
	)
	rows = frappe.db.sql(
		f"""
		select u.name, u.username, u.full_name, u.user_image, w.email
		{organisation.PEOPLE} {found}
		order by u.name in %(admins)s desc, u.full_name, w.email
		limit %(limit)s offset %(start)s
		""",
		values,
		as_dict=True,
	)
	everyone = frappe.db.sql(f"select count(*) {organisation.PEOPLE}", values)[0][0]
	total = (
		frappe.db.sql(f"select count(*) {organisation.PEOPLE} {found}", values)[0][0] if words else everyone
	)
	return {
		"rows": [
			{
				"email": row.email,
				"username": row.username or "",
				"full_name": (row.full_name or "").strip() or row.username or row.email,
				"user_image": sharing.photo(row.user_image),
				"is_admin": row.name in managing,
				"is_you": row.name == user,
			}
			for row in rows
		],
		"total": total,
		"everyone": everyone,
	}


def _invited(domain: str, start: int = 0, limit: int = 0) -> dict:
	filters = {"domain": domain}
	rows = frappe.get_all(
		organisation.INVITE,
		filters=filters,
		fields=["email", "sent_on"],
		order_by="sent_on desc, name asc",
		limit_start=_within(start, 0, MAX_START),
		limit_page_length=_within(limit, BATCH, MAX_SHOWN),
	)
	return {
		"rows": [{"email": row.email, "sent": pretty_date(row.sent_on)} for row in rows],
		"total": frappe.db.count(organisation.INVITE, filters),
	}


def _removed(domain: str, start: int = 0, limit: int = 0) -> dict:
	people = _removed_people(domain)
	start = _within(start, 0, MAX_START)
	batch = people[start : start + _within(limit, BATCH, MAX_SHOWN)]
	accounts = sharing.persons([row.user for rows in batch for row in rows])
	return {"rows": [_out(rows, accounts) for rows in batch], "total": len(people)}


def _removed_people(domain: str) -> list[list]:
	"""The removal rows of `domain`, one list per person, newest first.

	A person is an account. Two who read one shared inbox both have a row for it, and stay two. Only
	an account that is gone is matched by mailbox: somebody who deleted theirs and came back is one
	person, when everything it was removed by is theirs, and nobody else's.
	"""
	rows = frappe.get_all(
		organisation.REMOVED,
		filters={"domain": domain},
		fields=["name", "user", "email", "mailbox", "creation"],
		order_by="creation asc, name asc",
		limit_page_length=0,
	)
	people = {}
	for row in rows:
		people.setdefault(row.user, []).append(row)
	_join_accounts_that_are_gone(people)
	found = [sorted(theirs, key=lambda row: (row.creation, row.name)) for theirs in people.values()]
	return sorted(found, key=lambda theirs: (theirs[-1].creation, theirs[-1].name), reverse=True)


def _join_accounts_that_are_gone(people: dict[str, list]) -> None:
	"""Give the rows of each deleted account to the one person who has all its mailboxes, if there is one."""
	boxes = {user: {row.mailbox for row in rows if row.mailbox} for user, rows in people.items()}
	readers = {}
	for user, theirs in boxes.items():
		for box in theirs:
			readers.setdefault(box, set()).add(user)

	exist = set(frappe.get_all(USER, filters={"name": ["in", list(people)]}, pluck="name"))
	for user in [one for one in people if one not in exist and boxes[one]]:
		others = set.intersection(*(readers[box] for box in boxes[user])) & people.keys() - {user}
		# Deleted twice: one person, whoever else reads that inbox.
		twins = [one for one in others if one not in exist and boxes[one] == boxes[user]]
		if twins or len(others) == 1:
			people[min(twins or others)] += people.pop(user)


def _out(rows: list, accounts: dict[str, dict]) -> dict:
	"""How a removed person shows. `key` names them to `add_back`. `accounts` are the ones that still exist."""
	who = next((accounts[row.user] for row in reversed(rows) if row.user in accounts), {})
	email = min(row.email for row in rows)
	return {
		"key": rows[0].name,
		"email": email,
		"username": who.get("username") or "",
		"full_name": who.get("full_name") or email,
		"user_image": who.get("user_image") or "",
		"removed": pretty_date(rows[0].creation),
	}


# ------------------------------------------------------------------ admins


@frappe.whitelist(methods=["POST"])
def become_admin(domain: str) -> None:
	"""The caller manages this organisation from now on, if nobody does. Two at once: one wins, the other is told who."""
	user = _member(domain, held=True)
	managing = admins(domain)
	if user in managing:
		return
	if managing:
		frappe.throw(
			_("{0} is already an admin. Ask them to add you.").format(
				sharing.person(managing[0])["full_name"]
			),
			frappe.ValidationError,
		)

	_save_admins(domain, [user])


@frappe.whitelist(methods=["POST"])
def make_admin(domain: str, email: str) -> None:
	"""Another member manages the organisation too."""
	require_admin(domain, held=True)
	who = _find(domain, email)
	managing = admins(domain)
	if who not in managing:
		_save_admins(domain, [*managing, who])


@frappe.whitelist(methods=["POST"])
def remove_admin(domain: str, email: str) -> None:
	"""Somebody stays a member and no longer manages. The caller may step down this way, unless they are the last."""
	require_admin(domain, held=True)
	who = _find(domain, email)
	managing = admins(domain)
	if who in managing:
		_refuse_none_left(managing, {who})
		_save_admins(domain, [one for one in managing if one != who])


def _refuse_none_left(managing: list[str], going: set[str]) -> None:
	if set(managing) <= going:
		frappe.throw(_("Add another admin first."), frappe.ValidationError)


def _save_admins(domain: str, users: list[str]) -> None:
	"""The caller holds the organisation. The document logs what changed (`SketchOrganisation.on_update`)."""
	doc = frappe.get_doc(ORGANISATION, domain)
	doc.set("admins", [{"user": user} for user in users])
	doc.save(ignore_permissions=True)


# ------------------------------------------------------------------ removing


@frappe.whitelist(methods=["GET"])
def removal_preview(domain: str, email: str) -> dict:
	"""What the confirm dialog says. Admins only.

	`prototypes` is how many by people here this member was invited to by name. `also_removed` is the
	work address of every other account that goes with theirs, because it uses the same mailbox.

	An invitation waiting at a private address of theirs is not counted: an admin who sees the count
	change would learn whose address it is (`sketch.email_invites`).
	"""
	require_admin(domain)
	who = _find(domain, email)
	going = organisation.leaving(domain, who)
	_refuse_none_left(admins(domain), going)
	at_work = set().union(*(organisation.addresses_at(domain, one) for one in going))
	return {
		"prototypes": len({row.prototype for _doctype, row in _seats(domain, going, at_work)}),
		"also_removed": sorted(_label(domain, one) for one in going - {who}),
	}


@frappe.whitelist(methods=["POST"])
def remove_member(domain: str, email: str, from_prototypes: bool = False) -> None:
	"""Take somebody out of the organisation, from their next request on.

	They keep their account and what they own. With `from_prototypes` they also lose their
	invitations to prototypes by people here, one waiting at a private address too.
	"""
	require_admin(domain, held=True)
	who = _find(domain, email)
	# Somebody with a second account under the same inbox goes with both.
	going = organisation.leaving(domain, who)
	managing = admins(domain)
	_refuse_none_left(managing, going)
	everywhere = set().union(*(organisation.addresses(one) for one in going))
	seats = _seats(domain, going, everywhere) if from_prototypes else []
	if going & set(managing):
		_save_admins(domain, [one for one in managing if one not in going])

	organisation.remove(domain, who)
	log(domain, REMOVED, who)
	for doctype, row in seats:
		frappe.db.delete(doctype, {"name": row.name})


@frappe.whitelist(methods=["POST"])
def add_back(domain: str, key: str) -> None:
	"""Undo a removal. They are a member again, never an admin, with whatever address they still have here."""
	require_admin(domain, held=True)
	rows = next((rows for rows in _removed_people(domain) if key in [row.name for row in rows]), None)
	if not rows:
		frappe.throw(_("Already added back."), frappe.DoesNotExistError)

	organisation.let_in(domain, rows)
	log(domain, ADDED_BACK, min(row.email for row in rows))


def _seats(domain: str, users: set[str], emails: set[str]) -> list[tuple]:
	"""`(doctype, row)` for each invitation of `users`, or waiting at `emails`, to a prototype by somebody here."""
	fields = ["name", "prototype"]
	rows = [
		(sharing.EDITOR, row)
		for row in frappe.get_all(
			sharing.EDITOR, filters={"user": ["in", sorted(users)]}, fields=fields, limit_page_length=0
		)
	]
	rows += [
		(email_invites.INVITE, row)
		for row in frappe.get_all(
			email_invites.INVITE,
			filters={"email": ["in", sorted(emails) or [""]]},
			fields=fields,
			limit_page_length=0,
		)
	]
	if not rows:
		return []

	owners = dict(
		frappe.get_all(
			sharing.PROTOTYPE,
			filters={"name": ["in", sorted({row.prototype for _doctype, row in rows})]},
			fields=["name", "owner"],
			as_list=True,
			limit_page_length=0,
		)
	)
	here = organisation.members(domain, sorted(set(owners.values()) - users))
	return [(doctype, row) for doctype, row in rows if owners.get(row.prototype) in here]


# ------------------------------------------------------------------ who is asking


def _member(domain: str, held: bool = False) -> str:
	"""The caller, who has to be in `domain`. With `held`, the organisation waits for this request (`hold`)."""
	user = sign_in.signed_in_user()
	here = organisation.includes(domain, user)
	if here and held:
		hold(domain)
		# Asked again: they may have been removed while this waited.
		here = organisation.includes(domain, user)
	if not here:
		# The same for an organisation that has members and one that has none.
		frappe.throw(_("You're not in this organisation."), frappe.PermissionError)
	return user


def require_admin(domain: str, held: bool = False) -> str:
	"""`_member`, for an admin of the organisation and nobody else."""
	user = _member(domain, held)
	if user not in admins(domain):
		frappe.throw(_("Only an admin can do this."), frappe.PermissionError)
	return user


def hold(domain: str) -> None:
	"""Make every other change to this organisation wait until this request ends.

	The commit starts a new transaction, and the lock is the first thing in it. So whatever is read
	after this was committed before the lock was given, not when the request began.
	"""
	if not frappe.db.exists(ORGANISATION, domain):
		frappe.get_doc({"doctype": ORGANISATION, "domain": domain}).insert(
			ignore_permissions=True, ignore_if_duplicate=True
		)
	frappe.db.commit()
	frappe.db.get_value(ORGANISATION, domain, "name", for_update=True)


def _find(domain: str, email: str) -> str:
	"""The account of the member with this work address at `domain`. The same refusal for anybody else."""
	email = (email or "").strip().lower()
	user = None
	if organisation.is_plain(email) and personal_email.domain_of(email) == domain:
		proved = {"name": email, "source": organisation.CODE}
		user = frappe.db.get_value(organisation.CONFIRMED, proved, "user")
	if not user or not active(domain, [user]):
		frappe.throw(
			_("They're no longer in {0}.").format(organisation.name_of(domain)),
			frappe.DoesNotExistError,
		)
	return user


# ------------------------------------------------------------------ the log, and an account that goes


def log(domain: str, action: str, person: str) -> None:
	"""Who did what to whom. `person` and the session user are written as their address at the domain."""
	frappe.get_doc(
		{
			"doctype": LOG,
			"domain": domain,
			"action": action,
			"person": _label(domain, person),
			"done_by": _label(domain, frappe.session.user),
		}
	).insert(ignore_permissions=True)


def _label(domain: str, user: str) -> str:
	return min(organisation.addresses_at(domain, user), default=user)


def forget(user: str) -> None:
	"""This person's account is going, and their role with it, even the last admin's."""
	for row in frappe.get_all(ADMIN, filters={"user": user}, fields=["name", "parent"]):
		frappe.db.delete(ADMIN, {"name": row.name})
		log(row.parent, NOT_ADMIN, user)


def drop_duplicates_on_merge(old: str, new: str) -> None:
	"""Where both accounts are admins, the one merged into stays."""
	held = frappe.get_all(ADMIN, filters={"user": new}, pluck="parent")
	if held:
		frappe.db.delete(ADMIN, {"user": old, "parent": ["in", held]})
