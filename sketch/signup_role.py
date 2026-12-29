# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The role a new account gets, on every Frappe that Sketch runs on.

- Until November 2026 it is one role, `Portal Settings.default_role`.
- From December 2026 Portal Settings is gone. Website Settings holds a table, read and written
  through `get_signup_roles` and `add_signup_role`.
- A Frappe from between the two has neither.

Sketch makes accounts for an email code (`sketch.sign_in`), and core for a GitHub sign-in
(`sketch.oauth_hooks`). An account with no role can do nothing in Sketch, so where the site
names none it is `Sketch User`.
"""

import frappe
from frappe.website.doctype.website_settings import website_settings

from sketch.user_hooks import SKETCH_ROLE

PORTAL = "Portal Settings"


def roles() -> list[str]:
	"""The roles of a new account. Never none."""
	return _named() or [SKETCH_ROLE]


def set_up() -> None:
	"""Tell core to give `Sketch User` to everyone who signs up. Safe to run again."""
	if hasattr(website_settings, "add_signup_role"):
		website_settings.add_signup_role(SKETCH_ROLE)
	elif _has_portal() and _named() != [SKETCH_ROLE]:
		settings = frappe.get_single(PORTAL)
		settings.default_role = SKETCH_ROLE
		settings.flags.ignore_permissions = True
		settings.save()


def _named() -> list[str]:
	if hasattr(website_settings, "get_signup_roles"):
		return website_settings.get_signup_roles()
	role = frappe.db.get_single_value(PORTAL, "default_role") if _has_portal() else None
	return [role] if role else []


def _has_portal() -> bool:
	return bool(frappe.db.exists("DocType", PORTAL))
