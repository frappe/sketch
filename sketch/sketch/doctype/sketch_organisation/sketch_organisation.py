# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""An organisation's admins, one row per domain. A site's System Manager can correct them here.

The app's own writes go through `sketch.organisation_people`, which holds this row while it
decides. A Sketch User has no access to this table. The row says nothing about who is a member:
confirmed addresses do (`sketch.organisation`).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from sketch import organisation, organisation_people


class SketchOrganisation(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from sketch.sketch.doctype.sketch_organisation_admin.sketch_organisation_admin import (
			SketchOrganisationAdmin,
		)

		admins: DF.Table[SketchOrganisationAdmin]
		domain: DF.Data
	# end: auto-generated types

	def before_insert(self):
		self.domain = (self.domain or "").strip().lower()
		if not organisation.is_domain(self.domain):
			frappe.throw(_("{0} is not an organisation's email domain.").format(self.domain))

	def validate(self):
		users = [row.user for row in self.admins]
		if len(set(users)) != len(users):
			frappe.throw(_("Someone is listed twice."))

		for user in sorted(set(users) - self._admins_before()):
			if user not in organisation_people.active(self.domain, [user]):
				frappe.throw(_("{0} has no confirmed email at {1}.").format(user, self.domain))

	def on_update(self):
		"""Every change of role is logged here, whether the app or Desk made it."""
		before, now = self._admins_before(), {row.user for row in self.admins}
		by = frappe.session.user
		for user in sorted(now - before):
			action = organisation_people.BECAME_ADMIN if user == by else organisation_people.MADE_ADMIN
			organisation_people.log(self.domain, action, user)
		for user in sorted(before - now):
			organisation_people.log(self.domain, organisation_people.NOT_ADMIN, user)

	def _admins_before(self) -> set[str]:
		before = self.get_doc_before_save()
		return {row.user for row in before.admins} if before else set()
