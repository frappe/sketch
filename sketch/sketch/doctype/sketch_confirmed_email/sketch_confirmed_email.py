# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""One email address a person has proved is theirs, or that GitHub names for them (`source`).

Every write goes through `sketch.organisation`. A Sketch User has no access to this table.
"""

from frappe.model.document import Document

from sketch import organisation, personal_email


class SketchConfirmedEmail(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		domain: DF.Data
		email: DF.Data
		mailbox: DF.Data
		source: DF.Literal["Code", "GitHub"]
		user: DF.Link
	# end: auto-generated types

	def before_validate(self):
		self.domain = personal_email.domain_of(self.email)
		self.mailbox = organisation.mailbox(self.email)
