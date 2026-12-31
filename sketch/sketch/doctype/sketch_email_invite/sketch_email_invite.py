# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""An email address invited to one Prototype, until its person first opens it.

Every write goes through `sketch.email_invites`. A Sketch User has no access to this table.
"""

import frappe
from frappe.model.document import Document


class SketchEmailInvite(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		email: DF.Data
		prototype: DF.Data
	# end: auto-generated types

	def after_insert(self):
		from sketch import maps

		# As for an editor invited by username (`SketchPrototypeEditor`).
		maps.more_may_look(self.prototype)


def on_doctype_update():
	"""One row per address and Prototype."""
	frappe.db.add_unique("Sketch Email Invite", ["prototype", "email"], constraint_name="unique_email_invite")
