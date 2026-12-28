# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Keep a link's secret (`sketch.share_link`) out of the error reports a site may send to Sentry.

A report holds the request's address and the local variables of every function on the way to
the error, so the secret can be in it under any name, and nested in any value. Each secret
starts with a mark of its own, and this finds it by that.

Frappe starts Sentry when `FRAPPE_SENTRY_DSN` is set, before any app is loaded, and gives apps
no hook. So this wraps the last step before a report leaves, once in each process.
"""

import os
import re

from sketch.share_link import KEY_MARK

SECRET = re.compile(rf"{KEY_MARK}[\w-]+")
HIDDEN = "********"

#: One for errors, one for the timings a site may turn on.
LAST_STEPS = ("before_send", "before_send_transaction")


def before_request() -> None:
	if os.getenv("FRAPPE_SENTRY_DSN"):
		import sentry_sdk

		client = sentry_sdk.get_client()
		if client.is_active():
			guard(client.options)


def guard(options: dict) -> None:
	for step in LAST_STEPS:
		if not getattr(options.get(step), "hides_link_secrets", False):
			options[step] = _hiding(options.get(step))


def _hiding(send):
	def step(event, hint):
		event = hide(event)
		return send(event, hint) if send else event

	step.hides_link_secrets = True
	return step


def hide(value):
	"""`value` with every link secret in it covered, however deep. A report is plain JSON by now."""
	if isinstance(value, str):
		return SECRET.sub(HIDDEN, value)
	if isinstance(value, dict):
		return {hide(name): hide(one) for name, one in value.items()}
	if isinstance(value, list):
		return [hide(one) for one in value]
	return value
