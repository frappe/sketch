# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who changed an organisation's admins and members, whom, and when.

Written by `sketch.organisation_people.log`, read in Desk only, and kept when an account goes.
"""

from frappe.model.document import Document


class SketchOrganisationLog(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		action: DF.Literal["Became admin", "Made admin", "No longer admin", "Removed", "Added back"]
		domain: DF.Data
		done_by: DF.Data
		person: DF.Data
	# end: auto-generated types

	pass
