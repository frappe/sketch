# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""One address of a person who was removed from an organisation. Deleting every row of theirs adds them back.

Every write goes through `sketch.organisation`, which is also the one place that reads it. A
Sketch User has no access to this table.
"""

import frappe
from frappe.model.document import Document


class SketchOrganisationRemoval(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		domain: DF.Data
		email: DF.Data
		user: DF.Data
	# end: auto-generated types

	pass


def on_doctype_update():
	"""One row per address and account."""
	frappe.db.add_unique(
		"Sketch Organisation Removal",
		["domain", "email", "user"],
		constraint_name="unique_organisation_removal",
	)
