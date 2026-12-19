# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Mark every existing row a Prototype.

`kind` is new, and every list of prototypes filters on it
(`prototype.KIND_PROTOTYPE`): a row left empty would drop out of the gallery,
the feed and the agent's list.
"""

import frappe
from frappe.query_builder import DocType

from sketch import prototype


def execute():
	table = DocType("Sketch Prototype")
	(
		frappe.qb.update(table)
		.set(table.kind, prototype.KIND_PROTOTYPE)
		.where(table.kind.isnull() | (table.kind == ""))
		.run()
	)
