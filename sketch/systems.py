# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Design systems: who can use one, how many use it, making one, switching to one, deleting one.

A design system is a Sketch Prototype row of kind System (`prototype.KIND_SYSTEM`).
Its `src/system/**` is laid over every Prototype whose `system` names it
(`prototype_files.overlay`). The agent's tools (`sketch.mcp.tools`) and the
web API (`sketch.api`) both come here, so the rules hold the same on both doors.
"""

import frappe

from sketch import prototype, prototype_files, sharing, snapshots, thumbnails, versions

PROTOTYPE = "Sketch Prototype"


def address(name: str) -> str:
	"""`<username>/<slug>` of a row: the address every MCP tool takes for it."""
	row = frappe.db.get_value(PROTOTYPE, name, ["slug", "owner"], as_dict=True)
	return f"{sharing.username_of(row.owner)}/{row.slug}" if row else ""


def title_of(name: str | None) -> str:
	"""A design system's name for a version's words, "none" for no system."""
	if not name:
		return "none"

	return frappe.db.get_value(PROTOTYPE, name, "title") or "a deleted design system"


def usage(system: str, user: str) -> dict:
	"""How many Prototypes use this design system: in all, `user`'s own, and other people's."""
	owners = frappe.get_all(PROTOTYPE, filters={"system": system}, pluck="owner", limit_page_length=0)
	mine = sum(1 for owner in owners if owner == user)
	return {"total": len(owners), "mine": mine, "others": len(owners) - mine}


def reachable(ref: str):
	"""The design system `ref` names, when the session user owns it or was invited to it.

	`ref` is a slug of one's own or `<username>/<slug>`, the way every MCP tool
	names a row (`prototype.resolve_agent`). A Prototype is refused: only a
	System can be used or copied.
	"""
	doc = prototype.resolve_agent(ref)
	if doc.kind != prototype.KIND_SYSTEM:
		frappe.throw(
			frappe._("{0} is a prototype, not a design system. Call list_systems for yours.").format(ref),
			frappe.ValidationError,
		)

	return doc


def create(title: str, source=None):
	"""A new design system for the session user, empty or a copy of `source`'s whole tree.

	It counts toward the account's cap like any row (`prototype.check_room`). A
	copy takes the source's Pin, because its atoms were written for that
	Runtime, and starts its history with version 1.
	"""
	pin = source.pin if source and source.pin in prototype.available_pins() else None
	doc = prototype.create(title, pin, kind=prototype.KIND_SYSTEM)
	if source:
		tree = {
			p: c for p, c in prototype_files.read_tree(source.name).items() if not sharing.is_editor_path(p)
		}
		prototype_files.write_tree(doc.name, tree)
		versions.record_created(doc, f"Copied from the design system {address(source.name)}")

	return doc


def switch(doc, system, source: str):
	"""Point the Prototype `doc` at `system` (a System row, or None to remove the link).

	Refused while the Prototype holds files of its own under `src/system/`:
	those paths become the system's. The switch is one version with the files
	unchanged, so restoring the version before it switches back. Its Pin follows
	the system (`SketchPrototype._follow_system`). Returns the version, or None
	when the Prototype already uses that system.
	"""
	if doc.kind == prototype.KIND_SYSTEM:
		frappe.throw(frappe._("A design system cannot use another design system."), frappe.ValidationError)

	versions.lock(doc.name)
	before = doc.system or None
	after = system.name if system else None
	if before == after:
		return None

	if after:
		refuse_own_system_files(doc.name)

	if versions.pending(doc.name):
		versions.commit(doc, "Unsaved changes, kept before changing the design system", source=source)

	# The commit wrote the row, and a save from the copy loaded before it is refused as stale.
	doc.reload()
	doc.system = after
	doc.save()
	version = versions.record(
		doc,
		versions.REQUEST,
		f"Design system: {title_of(before)} → {title_of(after)}",
		[],
		snapshots.capture(doc.name),
		source=source,
	)
	thumbnails.request_refresh(doc.name)
	return version


def refuse_own_system_files(name: str) -> None:
	"""Refuse a switch while the Prototype keeps files of its own where the system's would go."""
	own = [
		row["path"] for row in prototype_files.list_files(name) if prototype_files.is_system_path(row["path"])
	]
	if not own:
		return

	shown = ", ".join(own[:5]) + (f" and {len(own) - 5} more" if len(own) > 5 else "")
	frappe.throw(
		frappe._(
			"This prototype has its own files under src/system/ ({0}). A design system's files go there. "
			"Move them (for example to src/components/ or src/styles/), update the imports that name them, "
			"then switch again."
		).format(shown),
		frappe.ValidationError,
	)


def refuse_delete(doc) -> None:
	"""Refuse to delete a design system that Prototypes still use, with how many and whose."""
	if doc.kind != prototype.KIND_SYSTEM:
		return

	used = usage(doc.name, doc.owner)
	if not used["total"]:
		return

	frappe.throw(in_use_message(used["total"], used["others"]), frappe.ValidationError)


def release_users(doc) -> None:
	"""The Prototypes that use the design system `doc`, which is being deleted, stop using it."""
	if doc.kind != prototype.KIND_SYSTEM:
		return

	for name in frappe.get_all(PROTOTYPE, filters={"system": doc.name}, pluck="name", limit_page_length=0):
		frappe.db.set_value(PROTOTYPE, name, "system", None, update_modified=False)
		thumbnails.request_refresh(name)


def in_use_message(total: int, others: int) -> str:
	""" "Used in 6 prototypes, 2 of them other people's. Switch them to another design system first." """
	count = frappe._("1 prototype") if total == 1 else frappe._("{0} prototypes").format(total)
	if not others:
		whose = ""
	elif total == 1:
		whose = frappe._(", someone else's")
	elif others == total:
		whose = frappe._(", all of them other people's")
	elif others == 1:
		whose = frappe._(", 1 of them someone else's")
	else:
		whose = frappe._(", {0} of them other people's").format(others)

	switch_them = frappe._("Switch it") if total == 1 else frappe._("Switch them")
	return frappe._("Used in {0}{1}. {2} to another design system first.").format(count, whose, switch_them)


def mine_using(system: str, user: str) -> list[str]:
	"""The Prototypes of `user`'s own that use this design system, newest first."""
	return frappe.get_all(
		PROTOTYPE,
		filters={"system": system, "owner": user},
		pluck="name",
		order_by="creation desc",
		limit_page_length=0,
	)


def listed(user: str) -> list[str]:
	"""The design systems `user` can use: their own, newest first, then the ones shared with them."""
	own = frappe.get_all(
		PROTOTYPE,
		filters={"owner": user, "kind": prototype.KIND_SYSTEM},
		pluck="name",
		order_by="creation desc",
		limit_page_length=0,
	)
	return own + prototype.of_kind(sharing.shared_with(user), prototype.KIND_SYSTEM)


def info(name: str, user: str) -> dict:
	"""One design system as the agent and the page list it, for `user`."""
	row = frappe.db.get_value(PROTOTYPE, name, ["name", "title", "slug", "owner", "pin"], as_dict=True)
	owner = sharing.person(row.owner)
	used = usage(name, user)
	return {
		"id": row.name,
		"slug": row.slug if row.owner == user else f"{owner['username']}/{row.slug}",
		"name": row.title,
		"owner": {"username": owner["username"], "name": owner["full_name"]},
		"pin": row.pin,
		"used_by": {"mine": used["mine"], "others": used["others"]},
		"can_edit": row.owner == user,
	}
