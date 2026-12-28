# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The secret in the address of a Prototype shared with "Anyone with the link".

A slug can be guessed, so that address carries a secret: `/u/<username>/<slug>?key=<secret>`.
Without it a stranger gets the answer a private Prototype gives.

Only the shell reads `?key=`, once. A good key is exchanged for a cookie the page's scripts
cannot read, and everything the page loads after that (the frame, comments, pictures)
is let in by the cookie. So the secret stays out of the frame's URL, where the Prototype's
own code could read it, and out of every other request's URL.

That one request loses it before anything else looks (`before_request`), so Frappe's request
log and its error reports record the address without it. The web server in front of Frappe
writes its own access log, and still records it there.

The cookie holds a digest of the key, never the key. A new key, or none, ends every
cookie made from the old one at once, because each request compares it again (`held`).
"""

import base64
import hashlib
import hmac
import secrets
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import frappe

#: 192 bits.
KEY_BYTES = 24

#: What every secret starts with, so one can be known wherever it turns up (`sketch.error_reports`).
KEY_MARK = "sklink_"

#: The secret's name in the address.
PARAM = "key"

COOKIE = "sketch_link_"
COOKIE_SECONDS = 30 * 24 * 60 * 60

#: One cookie per Prototype. Past this many, the rest go, so the Cookie header stays small.
MAX_COOKIES = 20


def new_key() -> str:
	return KEY_MARK + secrets.token_urlsafe(KEY_BYTES)


def before_request() -> None:
	"""Take the secret out of a shell's address, and keep it for `open_with`."""
	request = frappe.local.request
	if not request.path.startswith("/u/") or PARAM not in request.args:
		return

	frappe.local.sketch_link_given = request.args[PARAM]
	frappe.form_dict.pop(PARAM, None)
	query = without_key(f"?{request.query_string.decode('latin1')}").lstrip("?")
	request.environ["QUERY_STRING"] = query
	# The whole address, for whoever logs it after us: gunicorn does.
	for whole in ("RAW_URI", "REQUEST_URI"):
		if whole in request.environ:
			request.environ[whole] = without_key(request.environ[whole])
	request.query_string = query.encode("latin1")
	# werkzeug works these out from the query once, and keeps them.
	for kept in ("args", "full_path", "url"):
		request.__dict__.pop(kept, None)


def open_with(name: str, key: str | None) -> None:
	"""Let this browser in when the secret in the address is the Prototype's `key`."""
	given = getattr(frappe.local, "sketch_link_given", None)
	if not key or not given or not _same(given, key):
		return

	grant = _digest(name, key)
	# For this request too: the cookie only comes back with the next one.
	_opened()[name] = grant
	manager = getattr(frappe.local, "cookie_manager", None)
	if manager is None:
		return

	manager.set_cookie(COOKIE + name, grant, max_age=COOKIE_SECONDS, httponly=True, samesite="Lax")
	others = [one for one in _cookies() if one.startswith(COOKIE) and one != COOKIE + name]
	manager.delete_cookie(others[MAX_COOKIES - 1 :])


def held(name: str, key: str | None, user: str) -> bool:
	"""True when this request comes from a browser that opened the current link of `name`.

	`user` has to be the one asking: a cookie says nothing about anybody else.
	"""
	if not key or user != frappe.session.user:
		return False

	grant = _opened().get(name) or _cookies().get(COOKIE + name)
	return bool(grant) and _same(grant, _digest(name, key))


def without_key(path: str) -> str:
	"""`path` with its secret taken out."""
	parts = urlsplit(path)
	pairs = parse_qsl(parts.query, keep_blank_values=True)
	query = [(name, value) for name, value in pairs if name != PARAM]
	if query == pairs:
		return path
	return urlunsplit(parts._replace(query=urlencode(query)))


def _opened() -> dict:
	if not hasattr(frappe.local, "sketch_opened_links"):
		frappe.local.sketch_opened_links = {}
	return frappe.local.sketch_opened_links


def _cookies() -> dict:
	request = getattr(frappe.local, "request", None)
	return getattr(request, "cookies", None) or {}


def _digest(name: str, key: str) -> str:
	digest = hashlib.sha256(f"{name}:{key}".encode()).digest()
	return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def _same(one: str, other: str) -> bool:
	# Bytes: `compare_digest` refuses text that is not ASCII, and the visitor sends this one.
	return hmac.compare_digest(one.encode("utf-8", "replace"), other.encode())
