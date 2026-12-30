# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""`Sketch Prototype.is_public` became `access`: a public Prototype is `public`, every other is `invited`.

Frappe keeps a removed field's column, so the old values are still there to read. They are
cleared as they move, for two reasons: a second run changes nothing, and code from before
this patch, put back on this site, shows a Prototype to too few people and never to too many.
"""

import frappe

from sketch import access

TABLE = "Sketch Prototype"
#: They start with `is_public`, which nothing reads now. `access` has its own.
OLD_INDEXES = ("public_feed", "public_feed_owner")


def execute():
	if not frappe.db.has_column(TABLE, "is_public"):
		return

	frappe.db.sql(
		"update `tabSketch Prototype` set access = %s, is_public = 0 where is_public = 1", access.PUBLIC
	)
	for index in OLD_INDEXES:
		if frappe.db.has_index(f"tab{TABLE}", index):
			frappe.db.sql_ddl(f"alter table `tab{TABLE}` drop index `{index}`")
