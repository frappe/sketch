# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Which outside hosts a Prototype reaches, and for what. It blocks nothing.

A Prototype is JavaScript one person wrote and another opens. The sandbox
(`sketch.viewer.SANDBOX`) keeps it away from Sketch, but it can still load any
script and send anything a visitor types to any server. A stricter rule would
stop that and would also break every Prototype that loads a web font or calls a
public API. So the rule goes out first as `Content-Security-Policy-Report-Only`:
the browser carries out every request as before, and tells this module about
each one the rule would have stopped. `bench sketch-outside-requests` reads it.

What is kept is one `outside_request` row (`sketch.events`) per Prototype, kind
and host a day: `connect api.github.com`. The browser also sends the page's
address, the full URL, the script's place and the policy, and all of that is
dropped here. A host is still text the page chose: one built from what a visitor
typed would be kept as it is. Like every event, a row also goes to Frappe's own
telemetry on a site that has it on (`sketch.events`).

## What this does not see

- A popup the Prototype opens, and a frame that sends itself to another page.
  This policy covers neither. Inside the shell the second goes nowhere: the
  shell's own `frame-src` (`sketch.viewer.SHELL_HEADERS`) refuses it.
- Image, video and audio addresses on `https`, which the rule allows. Data can
  leave in the address of an image.
- WebRTC, `<link rel="prefetch">`, and an address that is a bare IPv6 number.
- In Safari, a request made inside a worker.
- A Prototype nobody opened, and a visitor whose browser blocks reports.

## Anyone can post here

The browser sends reports from an opaque origin, with no cookie, so there is no
session to check. In its place each page carries a signature for its own
Prototype, good for a day (`signature.REPORT`). Somebody who may not open a
Prototype has none, and is refused before anything is read. Somebody who may can
still report a made-up host for it: the page's own code could ask for that host
and get the same row, so read a row as "this page said so". The limits below
bound how many rows that makes. A page can use its rows up on made-up hosts to
hide a real one, so a day on which a limit refused one has a row that says so
(`FULL`).

The answer is an empty 204 whatever came in, so it says nothing about which
Prototypes exist.
"""

import json
import re
from urllib.parse import urlencode, urlsplit

import frappe
from frappe.utils import cint
from werkzeug.exceptions import HTTPException
from werkzeug.wrappers import Response

from sketch import events, signature, throttle, visits

#: Where the browser posts. `report-uri` and not the newer `report-to`: from
#: this sandboxed frame Chromium and WebKit both send the first, and Chromium
#: sent nothing for the second, and nothing at all when a page named both.
PATH = "/sketch-outside-request"

#: What a Prototype may do without a report. `'self'` is Sketch's own host, also
#: in an opaque origin. The two `'unsafe-*'` words are what the Runtime needs: it
#: compiles with `new Function` and writes its import map and styles inline.
#: `sandbox` and `frame-ancestors` are in the header that is enforced.
RULE = "; ".join(
	(
		"default-src 'none'",
		"script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:",
		"style-src 'self' 'unsafe-inline'",
		"img-src 'self' data: blob: https:",
		"media-src 'self' data: blob: https:",
		"font-src 'self' data:",
		"connect-src 'self'",
		"worker-src 'self' blob:",
		"form-action 'none'",
		"base-uri 'none'",
		"object-src 'none'",
	)
)

#: The part of the rule a request met, as the browser names it, and the kind a
#: row carries. Anything else is not a request to a host.
KINDS = {
	"connect-src": "connect",
	"script-src": "script",
	"script-src-elem": "script",
	"style-src": "style",
	"style-src-elem": "style",
	"font-src": "font",
	"frame-src": "frame",
	"form-action": "form",
	"img-src": "image",
	"media-src": "media",
	"object-src": "object",
}

#: A WebSocket is an HTTP request that stays open. Everything else is dropped:
#: `data`, `blob`, `inline`, and a browser extension's own `chrome-extension:`.
SCHEMES = ("http", "https", "ws", "wss")

HOST = re.compile(r"[a-z0-9_]([a-z0-9_-]{0,62})(\.[a-z0-9_]([a-z0-9_-]{0,62}))*")

#: Longer than any real host, and short enough that a row's `detail` holds the kind and all of it.
MAX_HOST = 120

#: A report is about 1 KB. The rest is room for a long URL in it.
MAX_BYTES = 64 * 1024

HOUR = 3600
DAY = 24 * HOUR

#: How many different things one address may report an hour, across all Prototypes.
REPORTS_PER_VISITOR = 60

#: How many rows one Prototype may get a day.
ROWS_PER_PROTOTYPE = 20

#: The one row more a Prototype gets on a day a limit refused a host, in the same
#: "kind host" shape. No host has brackets. "Maybe", because a refused host can be
#: one that somebody else's report already has a row for.
FULL = "any (maybe-more-hosts)"


def is_on() -> bool:
	"""On, unless the site config holds `"outside_request_log": 0`."""
	return bool(cint(frappe.conf.get("outside_request_log", 1)))


def headers(prototype: str) -> dict:
	"""The header that asks a browser to report, for this Prototype's own document."""
	if not is_on():
		return {}

	stamp = signature.mint(prototype, DAY, scope=signature.REPORT)
	query = urlencode({"prototype": prototype, **stamp})
	return {"Content-Security-Policy-Report-Only": f"{RULE}; report-uri {PATH}?{query}"}


def before_request() -> None:
	"""Take a report and end the request here, before Frappe looks for a page to serve.

	Site-wide, so every other path leaves on the first test.
	"""
	request = getattr(frappe.local, "request", None)
	if request is None or request.path != PATH:
		return

	try:
		take(request)
	except Exception:
		frappe.logger("sketch.events").error("could not take an outside request report", exc_info=True)

	raise HTTPException(response=Response(status=204))


def after_request(response, request) -> None:
	"""Give the same 204 for what Frappe refuses before `before_request`: a body
	it cannot parse or finds too large, or a session with no CSRF token."""
	if response is None or request is None or request.path != PATH or response.status_code == 204:
		return

	response.status_code = 204
	response.set_data(b"")
	response.headers.clear()


def take(request) -> None:
	"""Record one report, when it is a real one inside the limits. Cheapest test first."""
	if request.method != "POST" or not is_on():
		return

	prototype = request.args.get("prototype")
	if not signature.verify(
		prototype, request.args.get("exp"), request.args.get("sig"), scope=signature.REPORT
	):
		return

	found = read(request.get_data())
	if not found or is_own(found[1], request):
		return

	detail = within_limits(prototype, " ".join(found), visits.client_ip(request))
	if detail:
		events.record(events.OUTSIDE_REQUEST, user="", prototype=prototype, detail=detail)


def read(body: bytes) -> tuple[str, str] | None:
	"""(kind, host) from a browser's report, or None when it names no host Sketch would log."""
	if len(body) > MAX_BYTES:
		return None

	try:
		report = json.loads(body)["csp-report"]
		kind = KINDS[report["effective-directive"]]
		url = urlsplit(report["blocked-uri"])
		host = url.hostname or ""
	except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
		# Not logged: anyone can send junk, and a line for each would fill the disk.
		return None

	if url.scheme not in SCHEMES or len(host) > MAX_HOST or not HOST.fullmatch(host):
		return None

	return kind, host


def is_own(host: str, request) -> bool:
	"""True for Sketch's own host. Not `visits.is_own`: that also claims every
	`frappe.cloud` host, and a Prototype that calls somebody's site there is reaching outside."""
	own = urlsplit(f"//{request.host}").hostname
	return host == own or host.removeprefix("www.") in visits.own_hosts()


def within_limits(prototype: str, detail: str, visitor: str) -> str | None:
	"""The row this report earns: its own `detail`, `FULL` once, or None.

	A repeat from the same visitor stops first, so a map that loads a hundred
	tiles does not use up their hour. The day's row is claimed last, so a visitor
	over their limit cannot claim it and hide the host from everybody else.

	Every count fails closed. Without Redis there is no bound on the rows, and a
	missing row costs nothing: the next visitor reports the same host.
	"""

	def first(key: str, limit: int, seconds: int) -> bool:
		return throttle.allow(f"outside|{key}", limit, seconds, if_redis_fails=False)

	if not first(f"{visitor}|{prototype}|{detail}", 1, HOUR):
		return None
	is_within = first(visitor, REPORTS_PER_VISITOR, HOUR)
	if not frappe.db.exists("Sketch Prototype", prototype):
		return None
	if is_within:
		if not first(f"{prototype}|{detail}", 1, DAY):
			return None
		if first(prototype, ROWS_PER_PROTOTYPE, DAY):
			return detail
	return FULL if first(f"{prototype}|{FULL}", 1, DAY) else None
