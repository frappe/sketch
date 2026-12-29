# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who is in an organisation, who manages it, and taking somebody out: Settings → Organisation.

Nobody creates an organisation: it is the domain the caller confirmed a work email at
(`sketch.organisation`). It is never an argument here, so no call can reach another one.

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
#: Longer than any name or address worth typing whole.
MAX_QUERY = 100


# ------------------------------------------------------------------ reading


@frappe.whitelist(methods=["GET"])
def overview() -> dict | None:
	"""What Settings → Organisation opens with, or None for somebody with no organisation.

	`invited` and `removed` are an admin's to see, and None for anybody else.
	"""
	user = sign_in.signed_in_user()
	mine = organisation.of(user)
	if not mine:
		return None

	domain = mine["domain"]
	managing = admins(domain)
	is_admin = user in managing
	return {
		"domain": domain,
		"name": organisation.name_of(domain),
		"link": join_link(domain),
		"is_admin": is_admin,
		"admins": len(managing),
		"members": _members(domain, user, managing),
		"invited": _invited(domain) if is_admin else None,
		"removed": _removed(domain) if is_admin else None,
	}


@frappe.whitelist(methods=["GET"])
def members(search: str = "", start: int = 0) -> dict:
	"""One batch of the caller's colleagues: `{rows, total, everyone}`. `everyone` is the count before any search."""
	user, domain = _member()
	return _members(domain, user, admins(domain), search, start)


@frappe.whitelist(methods=["GET"])
def invited(start: int = 0) -> dict:
	"""One batch of the invites nobody has used yet. Admins only."""
	return _invited(_admin()[1], start)


@frappe.whitelist(methods=["GET"])
def removed(start: int = 0) -> dict:
	"""One batch of the people taken out, newest first. Admins only."""
	return _removed(_admin()[1], start)


def join_link(domain: str) -> str:
	return f"{prototype.site_url()}/join/{domain}"


def count(domain: str) -> int:
	"""How many people the member list holds."""
	return frappe.db.sql(f"select count(*) {_PEOPLE}", {"domain": domain})[0][0]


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


#: The people in the member list: at the domain, with an account that can sign in.
_PEOPLE = f"from `tabUser` u join {organisation.MEMBERS} w on w.user = u.name where u.enabled = 1"


def _members(domain: str, user: str, managing: list[str], search: str = "", start: int = 0) -> dict:
	"""Admins first, then by name."""
	words = (search or "").strip().lower()[:MAX_QUERY]
	values = {
		"domain": domain,
		# An empty list is no valid SQL.
		"admins": managing or [""],
		"start": max(int(start or 0), 0),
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
		{_PEOPLE} {found}
		order by u.name in %(admins)s desc, u.full_name, w.email
		limit {BATCH} offset %(start)s
		""",
		values,
		as_dict=True,
	)
	everyone = count(domain)
	return {
		"rows": [
			{
				"email": row.email,
				"username": row.username or "",
				"full_name": (row.full_name or "").strip() or row.username or row.email,
				"user_image": row.user_image or "",
				"is_admin": row.name in managing,
				"is_you": row.name == user,
			}
			for row in rows
		],
		"total": frappe.db.sql(f"select count(*) {_PEOPLE} {found}", values)[0][0] if words else everyone,
		"everyone": everyone,
	}


def _invited(domain: str, start: int = 0) -> dict:
	filters = {"domain": domain}
	rows = frappe.get_all(
		organisation.INVITE,
		filters=filters,
		fields=["email", "sent_on"],
		order_by="sent_on desc, name asc",
		limit_start=max(int(start or 0), 0),
		limit_page_length=BATCH,
	)
	return {
		"rows": [{"email": row.email, "sent": pretty_date(row.sent_on)} for row in rows],
		"total": frappe.db.count(organisation.INVITE, filters),
	}


def _removed(domain: str, start: int = 0) -> dict:
	people = _removed_people(domain)
	start = max(int(start or 0), 0)
	return {"rows": [_out(rows) for rows in people[start : start + BATCH]], "total": len(people)}


def _removed_people(domain: str) -> list[list]:
	"""The removal rows of `domain`, one list per person, newest first.

	Rows that share an account or an address are one person: somebody who deleted their account
	and came back with the same address has rows under both.
	"""
	rows = frappe.get_all(
		organisation.REMOVED,
		filters={"domain": domain},
		fields=["name", "user", "email", "creation"],
		order_by="creation asc, name asc",
		limit_page_length=0,
	)
	people, holds = [], {}
	for row in rows:
		keys = (("user", row.user), ("email", row.email))
		person = [row]
		for known in {id(holds[key]): holds[key] for key in keys if key in holds}.values():
			people.remove(known)
			person = known + person
		people.append(person)
		for one in person:
			holds["user", one.user] = holds["email", one.email] = person
	return people[::-1]


def _out(rows: list) -> dict:
	"""How a removed person shows. `key` names them to `add_back`."""
	account = next((row.user for row in reversed(rows) if frappe.db.exists(USER, row.user)), None)
	who = sharing.person(account) if account else {}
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
def become_admin() -> dict:
	"""The caller manages their organisation from now on, if nobody does. Two at once: one wins, the other is told who."""
	user, domain = _member(held=True)
	managing = admins(domain)
	if user in managing:
		return {"is_admin": True}
	if managing:
		frappe.throw(
			_("{0} already manages {1}. Ask them to make you an admin.").format(
				sharing.person(managing[0])["full_name"], organisation.name_of(domain)
			),
			frappe.ValidationError,
		)

	_save_admins(domain, [user])
	return {"is_admin": True}


@frappe.whitelist(methods=["POST"])
def make_admin(email: str) -> dict:
	"""Another member manages the organisation too."""
	_user, domain = _admin(held=True)
	who = _find(domain, email)
	managing = admins(domain)
	if who not in managing:
		_save_admins(domain, [*managing, who])
	return {"admins": len(admins(domain))}


@frappe.whitelist(methods=["POST"])
def remove_admin(email: str) -> dict:
	"""Somebody stays a member and no longer manages. The caller may step down this way, unless they are the last."""
	_user, domain = _admin(held=True)
	who = _find(domain, email)
	managing = admins(domain)
	if who in managing:
		_refuse_last(managing)
		_save_admins(domain, [one for one in managing if one != who])
	return {"admins": len(admins(domain))}


def _refuse_last(managing: list[str]) -> None:
	# The caller is an admin, so with one admin that is who this is about.
	if len(managing) < 2:
		frappe.throw(_("You're the only admin. Make someone else an admin first."), frappe.ValidationError)


def _save_admins(domain: str, users: list[str]) -> None:
	"""The caller holds the organisation. The document logs what changed (`SketchOrganisation.on_update`)."""
	doc = frappe.get_doc(ORGANISATION, domain)
	doc.set("admins", [{"user": user} for user in users])
	doc.save(ignore_permissions=True)


# ------------------------------------------------------------------ removing


@frappe.whitelist(methods=["GET"])
def removal_preview(email: str) -> dict:
	"""How many prototypes by people here this member was invited to by name, for the confirm dialog. Admins only."""
	_user, domain = _admin()
	who = _find(domain, email)
	managing = admins(domain)
	if who in managing:
		_refuse_last(managing)
	return {"prototypes": len({row.prototype for _doctype, row in _seats(domain, who)})}


@frappe.whitelist(methods=["POST"])
def remove_member(email: str, from_prototypes: bool = False) -> dict:
	"""Take somebody out of the organisation, from their next request on.

	They keep their account and what they own. With `from_prototypes` they also lose their
	invitations to prototypes by people here.
	"""
	_user, domain = _admin(held=True)
	who = _find(domain, email)
	managing = admins(domain)
	name = _label(domain, who)
	seats = _seats(domain, who) if from_prototypes else []
	if who in managing:
		_refuse_last(managing)
		_save_admins(domain, [one for one in managing if one != who])

	organisation.remove(domain, who)
	log(domain, REMOVED, name)
	for doctype, row in seats:
		frappe.db.delete(doctype, {"name": row.name})
	return {"prototypes": len({row.prototype for _doctype, row in seats})}


@frappe.whitelist(methods=["POST"])
def add_back(key: str) -> dict:
	"""Undo a removal. They are a member again, never an admin, with whatever address they still have here."""
	_user, domain = _admin(held=True)
	rows = next((rows for rows in _removed_people(domain) if key in [row.name for row in rows]), None)
	if not rows:
		frappe.throw(_("They were already added back."), frappe.DoesNotExistError)

	frappe.db.delete(organisation.REMOVED, {"name": ["in", [row.name for row in rows]]})
	log(domain, ADDED_BACK, min(row.email for row in rows))
	return {"email": min(row.email for row in rows)}


def _seats(domain: str, user: str) -> list[tuple]:
	"""`(doctype, row)` for each invitation of theirs to a prototype by somebody here.

	An invitation waiting at a private address of theirs is left out: an admin who sees the count
	change would learn whose address it is (`sketch.email_invites`).
	"""
	fields = ["name", "prototype"]
	rows = [
		(sharing.EDITOR, row)
		for row in frappe.get_all(sharing.EDITOR, filters={"user": user}, fields=fields, limit_page_length=0)
	]
	at_work = sorted(organisation.addresses_at(domain, user))
	rows += [
		(email_invites.INVITE, row)
		for row in frappe.get_all(
			email_invites.INVITE,
			filters={"email": ["in", at_work or [""]]},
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
	here = organisation.members(domain, sorted(set(owners.values()) - {user}))
	return [(doctype, row) for doctype, row in rows if owners.get(row.prototype) in here]


# ------------------------------------------------------------------ who is asking


def _member(held: bool = False) -> tuple[str, str]:
	"""The caller and their organisation. With `held`, the organisation waits for this request (`hold`)."""
	user = sign_in.signed_in_user()
	mine = organisation.of(user)
	if mine and held:
		hold(mine["domain"])
		# Asked again: they may have been removed while this waited.
		mine = mine if organisation.includes(mine["domain"], user) else None
	if not mine:
		frappe.throw(_("Add your work email first."), frappe.PermissionError)
	return user, mine["domain"]


def _admin(held: bool = False) -> tuple[str, str]:
	"""`_member`, for an admin of the organisation and nobody else."""
	user, domain = _member(held)
	if user not in admins(domain):
		frappe.throw(
			_("Only an admin of {0} can do this.").format(organisation.name_of(domain)),
			frappe.PermissionError,
		)
	return user, domain


def require_admin() -> tuple[str, str]:
	"""For the other modules an admin uses (`sketch.organisation_invites`)."""
	return _admin()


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
		user = frappe.db.get_value(organisation.CONFIRMED, email, "user")
	if not user or not active(domain, [user]):
		frappe.throw(
			_("That person is not in {0} any more.").format(organisation.name_of(domain)),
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
