# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""What a person or their agent wrote is stored as sent, in Code fields that are not printed."""

import frappe
from frappe.tests import IntegrationTestCase

from sketch import versions
from sketch.tests import utils

MARK = "<b>d2t-mark</b>"
#: Written as sent, past the cleaning core does on a save.
RAW = {
	"Sketch Comment": ("text", "anchor"),
	"Sketch Prototype": ("annotations", "pending_changes"),
	"Sketch Prototype Editor": ("annotations",),
	"Sketch Prototype Version": ("prompt", "summary", "action_label", "changes", "manifest"),
	"Sketch Agent": ("version",),
}


class TestStoredText(IntegrationTestCase):
	def test_every_raw_field_has_both_settings(self):
		for doctype, fields in RAW.items():
			for field in fields:
				with self.subTest(doctype=doctype, field=field):
					found = frappe.get_meta(doctype).get_field(field)
					self.assertEqual((found.fieldtype, found.print_hide), ("Code", 1))

	def test_no_other_field_skips_the_cleaning(self):
		for doctype in frappe.get_all("DocType", filters={"module": "Sketch"}, pluck="name"):
			for field in frappe.get_meta(doctype).fields:
				if field.ignore_xss_filter:
					with self.subTest(doctype=doctype, field=field.fieldname):
						self.assertIn(field.fieldname, RAW.get(doctype, ()))

	def test_the_print_page_leaves_it_out(self):
		owner = utils.make_user("storedtext", "d2tstoredtext")
		self.addCleanup(utils.drop_user, owner)
		doc = utils.make_prototype(owner, "d2t-stored-text", {"src/App.vue": "<template>x</template>"})
		self.addCleanup(utils.drop_prototype, doc.name)
		version = versions.record_created(doc, MARK)
		frappe.db.set_value(version.doctype, version.name, "summary", MARK)
		comment = frappe.get_doc(
			doctype="Sketch Comment", prototype=doc.name, author="d2tstoredtext", text=MARK, anchor=MARK
		).insert(ignore_permissions=True)

		for row, shown in ((version, "Kind"), (comment, "d2tstoredtext")):
			with self.subTest(doctype=row.doctype):
				html = frappe.get_print(row.doctype, row.name)
				self.assertIn(shown, html)
				self.assertNotIn("d2t-mark", html)
