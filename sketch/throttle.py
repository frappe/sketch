# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A count per key and fixed clock window, in Redis, for work Sketch skips past a limit.

Not `frappe.rate_limiter`: that refuses the request with a 429. The callers
here still answer as before and only skip the extra work, a background capture
or an analytics row.
"""

import time

import frappe


def allow(key: str, limit: int, seconds: int, if_redis_fails: bool = True) -> bool:
	"""True for the first `limit` calls with `key` in each window of `seconds`, False after.

	The windows are fixed clock windows, not rolling ones: the bound is per
	window, so a burst that spans two of them may get up to twice `limit`.

	Never raises. When Redis fails the call is allowed, as it was before this
	existed, unless the caller asks for the opposite with `if_redis_fails`. Only
	the part of `key` before the first `|` is logged then: the rest can be an
	address or a person.
	"""
	try:
		window = int(time.time() // seconds)
		name = frappe.cache().make_key(f"sketch-throttle|{key}|{window}")
		count = frappe.cache().incrby(name, 1)
		if count == 1:
			frappe.cache().expire(name, seconds)
	except Exception:
		frappe.logger("sketch").error(
			f"throttle {key.split('|')[0]} not counted", exc_info=True
		)
		return if_redis_fails

	return count <= limit
