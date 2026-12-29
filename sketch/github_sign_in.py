# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""GitHub sign-in opens an account only by its exact address.

Core finds the User with the address GitHub sends (`frappe.utils.oauth.get_user_record`).
"""

import frappe
from frappe import _
from frappe.utils.oauth import get_email, get_info_via_oauth, login_oauth_user

PROVIDER = "github"


@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def login_via_github(code: str, state: str) -> None:
	"""Core's `login_via_github`, with the address compared before core uses it."""
	info = get_info_via_oauth(PROVIDER, code)
	check_exact(get_email(info).lower())
	login_oauth_user(info, provider=PROVIDER, state=state)


def check_exact(email: str) -> None:
	"""Refuse an address the database matches with an account that is spelled differently."""
	found = frappe.db.get_value("User", email, "name")
	if found and found.lower() != email:
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)
