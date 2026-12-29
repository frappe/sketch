# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A request is signed in by its session cookie, and by nothing else in it.

Core also takes a session id from the address or the body (`Session.__init__`, frappe/sessions.py), before any hook
of this app runs, so `before_request` puts the cookie's session back. Core can also refuse a request before
`before_request` runs, with the cookies already set, so `after_request` drops those.

A Prototype's frame has an origin of its own, so what it asks Sketch for is cross-site. Session cookies are
SameSite=Lax and Chromium sends none with it; WebKit sends them. `is_lax` holds WebKit to the same rule.
"""

from urllib.parse import unquote

import frappe
from frappe.auth import CookieManager, HTTPRequest

#: Core signs in here with a password and resumes no session (`LoginManager.__init__`, frappe/auth.py).
PASSWORD_LOGIN = "/api/method/login"

CHECKED_FLAG = "sketch_session_checked"


def before_request() -> None:
	request = frappe.request
	if request.method == "OPTIONS" or request.path == PASSWORD_LOGIN:
		return

	sid = unquote(request.cookies.get("sid", "Guest")) if is_lax(request) else "Guest"
	if frappe.session.sid != sid:
		frappe.local.response.pop("session_expired", None)
		frappe.local.form_dict.sid = sid
		frappe.local.http_request = HTTPRequest()

	frappe.local.flags[CHECKED_FLAG] = True


def after_request(response, request) -> None:
	"""Runs before core writes its cookies on the answer (`process_response`, frappe/app.py)."""
	refused_early = request.path != PASSWORD_LOGIN and not frappe.local.flags.get(CHECKED_FLAG)
	if refused_early or not is_lax(request):
		frappe.local.cookie_manager = CookieManager()


def is_lax(request) -> bool:
	"""Whether a SameSite=Lax cookie belongs on this request: Sketch's own, or a link followed to it.

	A browser that sends no Sec-Fetch headers, and anything that is not a browser, passes.
	"""
	if request.headers.get("Sec-Fetch-Site") != "cross-site":
		return True

	return request.method in ("GET", "HEAD") and request.headers.get("Sec-Fetch-Dest") == "document"
