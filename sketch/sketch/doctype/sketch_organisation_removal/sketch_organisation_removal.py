# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""One mailbox of a person who was removed from an organisation. Deleting every row of theirs adds them back.

Every write goes through `sketch.organisation`, which is also the one place that reads it. A
Sketch User has no access to this table.
"""

import frappe
from frappe.model.document import Document

from sketch import organisation


class SketchOrganisationRemoval(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		domain: DF.Data
		email: DF.Data
		mailbox: DF.Data
		user: DF.Data
	# end: auto-generated types

	def before_validate(self):
		self.mailbox = organisation.mailbox(self.email)


def on_doctype_update():
	"""One row per address and account. The index is for `organisation.MEMBERS`, which asks by account."""
	frappe.db.add_index("Sketch Organisation Removal", ["domain", "user"])
	frappe.db.add_unique(
		"Sketch Organisation Removal",
		["domain", "email", "user"],
		constraint_name="unique_organisation_removal",
	)
