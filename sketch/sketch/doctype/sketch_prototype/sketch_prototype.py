# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

#: Fields Sketch alone writes, through `frappe.db.set_value`, with what a new Prototype starts with.
SERVER_FIELDS = {"pending_changes": None, "annotations": None, "annotations_epoch": 0, "moved_from_pin": None}


class SketchPrototype(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		annotations: DF.LongText | None
		annotations_epoch: DF.Int
		is_public: DF.Check
		kind: DF.Literal["Prototype", "System"]
		like_count: DF.Int
		pending_changes: DF.LongText | None
		moved_from_pin: DF.Data | None
		pin: DF.Data
		slug: DF.Data
		system: DF.Link | None
		title: DF.Data
		tree_modified: DF.Datetime | None
	# end: auto-generated types

	def before_insert(self):
		"""The rules of a new Prototype, on every path that makes one: the app, MCP, REST and Desk.

		The owner's row held for the account cap (`after_insert` counts it), a
		username for an owner who has none (it is in the link), a slug made from
		the title (or a slug sent with it), freed per owner, and an installed Pin.
		An empty tree sorts by its creation, the way the gallery card reads it,
		whatever `tree_modified` was sent.
		"""
		from sketch import prototype, user_hooks

		prototype.hold_room(self.owner)
		user_hooks.ensure_username(self.owner)
		self.slug = prototype.free_slug(prototype.slugify(self.slug or self.title), self.owner)
		self.pin = self.pin or prototype.newest_pin()
		for field, start in SERVER_FIELDS.items():
			self.set(field, start)
		self.tree_modified = self.creation

	def after_insert(self):
		"""The account cap, counted now the row is in (`prototype.check_room`) and before anything else is written.

		`check_room` undoes a refused row, so it is gone whoever catches the error.
		"""
		from sketch import events, prototype

		prototype.check_room(self.owner)
		# A design system is not a prototype made: the "time to first prototype" report reads this event.
		if self.kind == prototype.KIND_SYSTEM:
			return

		first = not frappe.db.exists(
			"Sketch Prototype",
			{"owner": self.owner, "kind": prototype.KIND_PROTOTYPE, "name": ("!=", self.name)},
		)
		events.record(
			events.PROTOTYPE_CREATED,
			user=self.owner,
			prototype=self.name,
			detail="first" if first else "more",
		)

	def validate(self):
		from sketch import prototype

		if self.system:
			self._follow_system()

		if self.has_value_changed("pin"):
			prototype.check_pin(self.pin)

		if self.kind == prototype.KIND_SYSTEM and self.is_public:
			frappe.throw(
				frappe._("A design system can't be public yet. Share it with people instead."),
				frappe.ValidationError,
			)

		self._keep_fixed_fields()

	def on_update(self):
		"""A design system's Pin is its Prototypes' Pin too, so a change to it moves theirs."""
		from sketch import prototype

		if self.kind == prototype.KIND_SYSTEM and self.has_value_changed("pin"):
			frappe.db.set_value(
				"Sketch Prototype", {"system": self.name}, "pin", self.pin, update_modified=False
			)

	def _follow_system(self):
		"""The Pin rule: a Prototype that uses a design system renders on the system's Pin.

		The system's atoms are written for its Runtime, so the Prototype's own Pin
		is never set apart from it. Who may use the system is checked when the
		link is set, not on every later save.
		"""
		from sketch import prototype

		pin = frappe.db.get_value("Sketch Prototype", self.system, "pin") or self.pin
		if self.has_value_changed("system"):
			prototype.check_system(self)
		elif self.has_value_changed("pin") and self.pin != pin:
			frappe.throw(frappe._("Change the design system's runtime"), frappe.ValidationError)

		self.pin = pin

	def _keep_fixed_fields(self):
		"""Keep what Sketch alone writes. The slug, in every shared link, is `set_only_once`.

		A save writes every field, so one from a doc loaded before an agent's
		commit would put back the pending list as it was then. The stored value
		stays, whoever sent another. `tree_modified` too: the files set it
		(`prototype_files.sync_tree_modified`), and the public feed sorts on it.
		"""
		before = self.get_doc_before_save()
		if not before:
			return

		for field in (*SERVER_FIELDS, "tree_modified"):
			self.set(field, before.get(field))

	def on_trash(self):
		"""Delete the on-disk tree. Without this, orphan directories build up.

		A force delete skips the link check, so the Version rows go too. The
		card images (`sketch/thumbnails.py`) and the version snapshots
		(`sketch/snapshots.py`) live outside the tree, so they need their own
		lines.

		A design system that Prototypes use is not deleted (`systems.refuse_delete`),
		unless the delete is forced, as when its owner's account goes. Then the
		Prototypes that used it stop using it, so their `src/system/` is theirs again.
		"""
		from functools import partial

		from sketch import snapshots, systems, thumbnails
		from sketch.prototype_files import delete_tree

		if self.flags.force_delete:
			systems.release_users(self)
		else:
			systems.refuse_delete(self)

		frappe.db.delete("Sketch Prototype Version", {"prototype": self.name})
		frappe.db.delete("Sketch Comment", {"prototype": self.name})
		frappe.db.delete("Sketch Prototype Editor", {"prototype": self.name})
		frappe.db.delete("Sketch Prototype Like", {"prototype": self.name})
		frappe.db.delete("Sketch Seen", {"prototype": self.name})
		frappe.db.delete("Sketch Variant Stamp", {"prototype": self.name})
		delete_tree(self.name)
		thumbnails.forget(self.name)
		# After the commit, so a delete that rolls back keeps its history.
		frappe.db.after_commit.add(partial(snapshots.forget, self.name))


def on_doctype_update():
	"""One slug per owner, and the two indexes the public feed pages on (`sketch/feed.py`).

	Two users can both hold the slug `dashboard`. The feed reads newest first,
	from everyone or from one owner, and its cursor is the whole sort key.
	"""
	frappe.db.add_unique("Sketch Prototype", ["owner", "slug"], constraint_name="unique_owner_slug")
	frappe.db.add_index("Sketch Prototype", ["is_public", "tree_modified", "creation", "name"], "public_feed")
	frappe.db.add_index(
		"Sketch Prototype", ["is_public", "owner", "tree_modified", "creation", "name"], "public_feed_owner"
	)
