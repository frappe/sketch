# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Give the rows made before `mailbox` and `domain` existed theirs.

Running it again changes one thing: a removed person holds a shared inbox again that Add back let
go of (`organisation.let_in`).
"""

import frappe

from sketch import organisation, personal_email


def execute():
	for doctype in (organisation.CONFIRMED, organisation.REMOVED, organisation.INVITE):
		for row in frappe.get_all(doctype, fields=["name", "email"], limit_page_length=0):
			values = {"mailbox": organisation.mailbox(row.email)}
			if doctype == organisation.CONFIRMED:
				values["domain"] = personal_email.domain_of(row.email)
			frappe.db.set_value(doctype, row.name, values, update_modified=False)
	# Until now nobody counted as a member, and a page opened in the middle of the migrate kept that answer.
	frappe.cache.delete_keys(organisation._count_key(""))
