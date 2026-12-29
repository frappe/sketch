# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Saving a Prototype, a version or a token tells nobody the email of who saved it (`sketch.silent_save`)."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import versions
from sketch.sketch.doctype.sketch_token import sketch_token
from sketch.tests import utils


class TestSilentSave(IntegrationTestCase):
	def test_a_save_tells_nobody_who_saved(self):
		owner = utils.make_user("silent", "d2tsilent")
		self.addCleanup(utils.drop_user, owner)
		self.addCleanup(frappe.set_user, "Administrator")
		made = utils.make_prototype(owner, "d2t-silent")
		self.addCleanup(utils.drop_prototype, made.name)

		with set_user(owner), patch("frappe.publish_realtime") as publish:
			doc = frappe.get_doc("Sketch Prototype", made.name)
			doc.title = "Saved"
			doc.save()
			versions.record_created(doc, "Made")
			sketch_token.get_or_create(owner)
			sketch_token.regenerate(owner)
		self.assertNotIn(owner, str(publish.mock_calls))
