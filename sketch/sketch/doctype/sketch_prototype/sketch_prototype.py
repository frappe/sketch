# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from sketch.silent_save import SilentSave

#: Fields Sketch alone writes, through `frappe.db.set_value`, with what a new Prototype starts with.
SERVER_FIELDS = {
	"pending_changes": None,
	"annotations": None,
	"annotations_epoch": 0,
	"moved_from_pin": None,
	"like_count": 0,
}


class SketchPrototype(SilentSave, Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		access: DF.Literal["invited", "domain", "link", "public"]
		access_domain: DF.Data | None
		annotations: DF.LongText | None
		annotations_epoch: DF.Int
		is_page: DF.Check
		like_count: DF.Int
		link_key: DF.Data | None
		pending_changes: DF.LongText | None
		moved_from_pin: DF.Data | None
		pin: DF.Data
		slug: DF.Data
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
		first = not frappe.db.exists("Sketch Prototype", {"owner": self.owner, "name": ("!=", self.name)})
		events.record(
			events.PROTOTYPE_CREATED,
			user=self.owner,
			prototype=self.name,
			detail="first" if first else "more",
		)

	def validate(self):
		from sketch import access, prototype

		if self.has_value_changed("pin"):
			prototype.check_pin(self.pin)

		access.settle(self)
		self._keep_fixed_fields()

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

	def on_update(self):
		from sketch import access, maps

		if access.opened_up(self):
			maps.more_may_look(self.name)

	def on_trash(self):
		"""Delete the on-disk tree. Without this, orphan directories build up.

		A force delete skips the link check, so the Version rows go too. The
		card images (`sketch/thumbnails.py`), the map (`sketch/maps.py`) and the version snapshots
		(`sketch/snapshots.py`) live outside the tree, so they need their own
		lines.
		"""
		from functools import partial

		from sketch import maps, snapshots, thumbnails
		from sketch.prototype_files import delete_tree

		frappe.db.delete("Sketch Prototype Version", {"prototype": self.name})
		frappe.db.delete("Sketch Comment", {"prototype": self.name})
		frappe.db.delete("Sketch Prototype Editor", {"prototype": self.name})
		frappe.db.delete("Sketch Email Invite", {"prototype": self.name})
		frappe.db.delete("Sketch Prototype Like", {"prototype": self.name})
		frappe.db.delete("Sketch Seen", {"prototype": self.name})
		frappe.db.delete("Sketch Variant Stamp", {"prototype": self.name})
		delete_tree(self.name)
		thumbnails.forget(self.name)
		maps.forget(self.name)
		# After the commit, so a delete that rolls back keeps its history.
		frappe.db.after_commit.add(partial(snapshots.forget, self.name))


def on_doctype_update():
	"""One slug per owner, and the indexes the lists read: the public feed's two (`sketch/feed.py`) and an organisation's.

	Two users can both hold the slug `dashboard`. A list reads newest first, and the feed's
	cursor is the whole sort key.
	"""
	frappe.db.add_unique("Sketch Prototype", ["owner", "slug"], constraint_name="unique_owner_slug")
	newest = ["tree_modified", "creation", "name"]
	frappe.db.add_index("Sketch Prototype", ["access", *newest], "access_newest")
	frappe.db.add_index("Sketch Prototype", ["access", "owner", *newest], "access_owner_newest")
	frappe.db.add_index("Sketch Prototype", ["access", "access_domain", *newest], "access_domain_newest")
