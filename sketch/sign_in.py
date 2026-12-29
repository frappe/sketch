# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A sign-in opens an account only by its exact address."""

import frappe
from frappe import _


def require_exact_address(login_manager) -> None:
	"""The first `on_login` hook: refuse an address the database matches with an account spelled differently.

	Core finds the User with the address the provider sent, and the database compares it loosely. It then
	signs in with the address as sent, whichever URL, provider or emailed link the sign-in came through,
	so this one place covers those. Not an invitation from Desk, which core accepts before it signs in, or
	LDAP, which signs in with the name it found: Sketch uses neither. It runs before core makes the session or commits, so what core
	wrote on the account so far (the social login row) is rolled back with the refusal.
	"""
	sent = login_manager.user or ""
	found = frappe.db.get_value("User", sent, "name")
	if found and found.lower() != sent.lower():
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)
