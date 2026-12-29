# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Inviting someone by their email address. Sketch sends them nothing: the owner sends the link.

The address waits as one `Sketch Email Invite` row. Whoever has proved it is theirs
(`organisation.addresses`) is an invited editor from that moment, and nobody else is: an
address in a profile proves nothing, and for a work address neither does GitHub, so the page that
does not open offers to confirm one (`sketch.viewer`). When that person first opens the Prototype, or their agent
first works on it, the address becomes their editor's seat (`claim`), and from then on they are
an editor like any other (`sketch.sharing`).

Until then the owner is never told whether the address has an account, or whose it is. So
nothing here looks for one, the dialog shows the address alone, and every list of editors by
name leaves the person out. That holds for someone who is also invited by username: the two
rows become one when they next open the Prototype.

Only the owner ever sees an address. Rows are removed without the copy Frappe keeps of a
deleted document.
"""

import frappe

from sketch import organisation, sharing, welcome

INVITE = "Sketch Email Invite"


def address(typed: str | None) -> str | None:
	"""The address in what the owner typed, or None when it is a username, with or without a leading "@"."""
	from sketch import sign_in

	typed = (typed or "").strip()
	if "@" not in typed[1:]:
		return None

	try:
		return sign_in.clean_email(typed)
	except frappe.ValidationError:
		frappe.clear_last_message()
		frappe.throw(frappe._("Enter a full email address."), frappe.ValidationError)


def invite(doc, email: str) -> None:
	"""Invite `email` to `doc`. The caller has checked that the session user owns it.

	The answer is the same whether or not the address has an account.
	"""
	from sketch import versions

	own = {
		(frappe.db.get_value("User", doc.owner, "email") or "").lower(),
		*organisation.addresses(doc.owner),
	}
	if email in own:
		frappe.throw(frappe._("That's you"), frappe.ValidationError)

	versions.lock(doc.name)
	seat = frappe.db.get_value(sharing.EDITOR, {"prototype": doc.name, "invited_as": email}, "user")
	if seat or frappe.db.exists(INVITE, {"prototype": doc.name, "email": email}):
		who = sharing.person(seat)["full_name"] if seat else email
		frappe.throw(frappe._("{0} is already an editor").format(who), frappe.ValidationError)

	frappe.db.savepoint(sharing.SEAT)
	frappe.get_doc({"doctype": INVITE, "prototype": doc.name, "email": email}).insert(ignore_permissions=True)
	sharing.refuse_past_cap(doc.name)


def remove(name: str, email: str) -> bool:
	"""Take the address off the Prototype. False when it is not on it, or is somebody's seat by now."""
	row = {"prototype": name, "email": email}
	found = bool(frappe.db.exists(INVITE, row))
	frappe.db.delete(INVITE, row)
	return found


def waiting(name: str) -> list:
	"""The addresses invited to the Prototype whose person has not opened it. For the owner only."""
	return frappe.get_all(
		INVITE, filters={"prototype": name}, fields=["email", "creation"], limit_page_length=0
	)


def since(name: str, user: str):
	"""When an address this person has proved was invited to the Prototype, or None."""
	rows = _mine(waiting(name), user)
	return min(row.creation for row in rows) if rows else None


def shared_with(user: str) -> list:
	"""`{prototype, creation}` for each Prototype an address of this person's is invited to, never one of their own."""
	mine = organisation.addresses(user)
	if not mine:
		return []

	rows = frappe.get_all(
		INVITE, filters={"email": ["in", sorted(mine)]}, fields=["prototype", "creation"], limit_page_length=0
	)
	return [row for row in rows if sharing.owner_of(row.prototype) not in (None, user)]


def claim(name: str, user: str) -> None:
	"""This person opened the Prototype: their addresses invited to it become their one seat."""
	from sketch import versions

	if not since(name, user) or welcome.pending(user):
		return

	versions.lock(name)
	# Read again under the lock: the owner may have removed it a moment ago.
	held = frappe.db.get_values(
		INVITE, {"prototype": name}, ["name", "email", "creation"], as_dict=True, for_update=True
	)
	rows = sorted(_mine(held, user), key=lambda row: row.creation)
	if not rows:
		return

	if sharing.owner_of(name) != user:
		seat = {"prototype": name, "user": user}
		invited = {"invited_as": rows[0].email}
		if not frappe.db.exists(sharing.EDITOR, seat):
			frappe.get_doc({"doctype": sharing.EDITOR, **seat}).insert(ignore_permissions=True)
			# Invited then, not now: the order in the dialog and what is new to them both count from it.
			invited["creation"] = rows[0].creation
		frappe.db.set_value(sharing.EDITOR, seat, invited, update_modified=False)
	frappe.db.delete(INVITE, {"name": ["in", [row.name for row in rows]]})


def forget_user(user: str) -> None:
	"""Remove the invites waiting for an address this person has proved. Their account is going."""
	mine = organisation.addresses(user)
	if mine:
		frappe.db.delete(INVITE, {"email": ["in", sorted(mine)]})


def _mine(rows: list, user: str) -> list:
	if not rows:
		return []

	mine = organisation.addresses(user)
	return [row for row in rows if row.email in mine]
