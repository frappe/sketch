# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""An address an admin emailed the join link to, until it joins. It grants nothing.

Every write goes through `sketch.organisation_invites`. A Sketch User has no access to this table.
"""

from frappe.model.document import Document

from sketch import organisation


class SketchOrganisationInvite(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		domain: DF.Data
		email: DF.Data
		invited_by: DF.Data | None
		mailbox: DF.Data
		sent_on: DF.Datetime
	# end: auto-generated types

	def before_validate(self):
		self.mailbox = organisation.mailbox(self.email)
