# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A count per key and fixed clock window, in Redis, for work Sketch skips past a limit.

Not `frappe.rate_limiter`: that refuses the request with a 429. The callers
here still answer as before and only skip the extra work, a background capture
or an analytics row.
"""

import time

import frappe


def allow(key: str, limit: int, seconds: int) -> bool:
	"""True for the first `limit` calls with `key` in each window of `seconds`, False after.

	The windows are fixed clock windows, not rolling ones: the bound is per
	window, so a burst that spans two of them may get up to twice `limit`.

	Never raises. When Redis fails the call is allowed, as it was before this
	existed.
	"""
	try:
		window = int(time.time() // seconds)
		name = frappe.cache().make_key(f"sketch-throttle|{key}|{window}")
		count = frappe.cache().incrby(name, 1)
		if count == 1:
			frappe.cache().expire(name, seconds)
	except Exception:
		frappe.logger("sketch").error(f"throttle {key} not counted", exc_info=True)
		return True

	return count <= limit


def give_back(key: str, seconds: int) -> None:
	"""Uncount one `allow` whose work did not happen, such as an email that never went out. Never raises."""
	try:
		name = f"sketch-throttle|{key}|{int(time.time() // seconds)}"
		# A new window has nothing to give back, and a count below zero would allow one more.
		if frappe.cache().exists(name):
			frappe.cache().incrby(frappe.cache().make_key(name), -1)
	except Exception:
		frappe.logger("sketch").error(f"throttle {key} not given back", exc_info=True)


def allow_client(key: str, client: str | None, per_client: int, per_site: int, seconds: int) -> bool:
	"""`allow` for one client and then for the whole site, so neither one client nor many together write
	without end. A client nobody can name (`client` is None) counts for the site alone."""
	if client is not None and not allow(f"{key}|{client}", per_client, seconds):
		return False
	return allow(key, per_site, seconds)
