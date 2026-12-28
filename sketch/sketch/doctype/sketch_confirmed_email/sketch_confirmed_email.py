# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""One email address a person has proved is theirs, at an organisation's domain.

Every write goes through `sketch.organisation`. A Sketch User has no access to this table.
"""

from frappe.model.document import Document


class SketchConfirmedEmail(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		email: DF.Data
		source: DF.Literal["Code", "GitHub", "Google"]
		user: DF.Link
	# end: auto-generated types

	pass
