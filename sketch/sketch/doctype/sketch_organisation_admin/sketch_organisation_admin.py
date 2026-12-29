# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""One admin of an organisation: a row of `Sketch Organisation`."""

from frappe.model.document import Document


class SketchOrganisationAdmin(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		user: DF.Link
	# end: auto-generated types

	pass
