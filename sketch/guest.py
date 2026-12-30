# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

import inspect

import frappe

# A newer Frappe asks each method a guest may call to say so when core sets it no rate limit. An older one has no such word.
_NO_RATE_LIMIT = (
	{"rate_limit": None} if "rate_limit" in inspect.signature(frappe.whitelist).parameters else {}
)


def guest_method(*methods: str):
	"""`frappe.whitelist` for a method a signed-out visitor calls. Sketch limits the ones that need it with `sketch.throttle`."""
	return frappe.whitelist(allow_guest=True, methods=list(methods), **_NO_RATE_LIMIT)
