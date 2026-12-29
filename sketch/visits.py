# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Visits: who comes to Sketch, signed in or not, and from where.

A page load of a public surface (`/`, `/feed`, `/features`, `/changelog`,
`/login`, `/u/<name>`, a Viewer) records one `visit` event through
`sketch.events.record`, which writes the `Sketch Event` row and, where the site
has Pulse on, sends the same event to Frappe's telemetry.

## What is collected

- **page**: which kind of page (`home`, `feed`, `viewer`, ...), never the URL.
- **visitor**: an id for the day, the way Plausible counts: a hash of the day's
  salt, the site, the visitor's IP address and their browser's User-Agent
  (`visitor_id`). The IP address and the User-Agent are used to make the hash
  and never stored, logged or sent anywhere. The salt is random and deleted the
  next day (`sketch.salts`), so an old id cannot be tied back to anyone. No
  cookie: a tool that keeps none is still one visitor, not one per page load.
  The same person on another day, or in another browser, is another visitor;
  people behind one address with the same browser are one.
- **source**: where this visitor first came from (first touch), kept in a
  cookie (`sketch_src`, one year) and copied onto the account at signup
  (`User.sketch_source`). `utm_source` wins over the referrer. A referrer that
  is one of Sketch's own addresses (`OWN_HOSTS`, the site's own names, any
  `*.frappe.cloud` host) is a move inside Sketch, not a source. A Frappe Cloud
  admin page (`admin-*.frappe.cloud`, where the owner logs in as a user) is
  direct: the owner typing their own address, not a place people come from.
- **referrer**: the host this load came from, normalised (`lnkd.in` and
  `linkedin.com` are both `linkedin`), never the path or query.
- **medium**, **campaign**: `utm_medium` and `utm_campaign`, when the first
  link carried them.
- **device**: `phone` or `desktop`, read from the User-Agent, which is not
  stored.

Crawlers and link-preview fetchers (LinkedInBot, Slackbot, headless browsers,
...) are skipped, and so is a browser that says it is driven by automation
(`navigator.webdriver`, `forget_automated`), and test traffic: a visitor who came with
`utm_source=test` (`TEST_SOURCES`). One visitor counts once per page kind per 30 minutes, so a
reload does not inflate the count.

Nothing here may break a page: every entry point swallows and logs.
"""

import hashlib
import hmac
import re
from urllib.parse import unquote, urlsplit

import frappe

from sketch import events, salts, throttle

#: The visitor's first source, `source|medium|campaign`. Set once, never moved.
SOURCE_COOKIE = "sketch_src"

COOKIE_MAX_AGE = 365 * 24 * 3600

#: One visit per visitor per page kind inside this window.
DEDUPE_SECONDS = 30 * 60

#: The account field the first-touch source is copied to at signup.
SOURCE_FIELD = "sketch_source"

DIRECT = "direct"
UNKNOWN = "unknown"

#: Set on `frappe.local` once the visitor id is made for this request.
LOCAL_VISITOR = "sketch_visitor"

#: Crawlers, link-preview fetchers, uptime checks, scripts and headless
#: browsers. A missing User-Agent counts as one too: every real browser sends it.
BOT = re.compile(
	r"bot|crawl|spider|slurp|preview|facebookexternalhit|facebot|headless|phantom|"
	r"puppeteer|playwright|lighthouse|pingdom|uptime|monitor|python|curl|wget|"
	r"httpclient|okhttp|go-http|java/|node-fetch|axios|undici|embedly|quora link|"
	r"whatsapp|telegram|discord|skype|vkshare|w3c_validator|outbrain|pinterest|"
	r"bitlybot|tumblr|nuzzel|flipboard|redditbot|applebot|yandex|baidu|ahrefs|semrush",
	re.IGNORECASE,
)

PHONE = re.compile(r"mobi|iphone|ipod|android.+mobile|windows phone", re.IGNORECASE)

#: Referrer hosts that are one source under a common name. Matched on the
#: host's last labels, so `www.linkedin.com` and `in.linkedin.com` both match.
SOURCES = {
	"linkedin.com": "linkedin",
	"lnkd.in": "linkedin",
	"com.linkedin.android": "linkedin",
	"t.co": "x",
	"x.com": "x",
	"twitter.com": "x",
	"facebook.com": "facebook",
	"fb.me": "facebook",
	"instagram.com": "instagram",
	"reddit.com": "reddit",
	"news.ycombinator.com": "hackernews",
	"github.com": "github",
	"youtube.com": "youtube",
	"youtu.be": "youtube",
	"slack.com": "slack",
	"discord.com": "discord",
	"bing.com": "bing",
	"duckduckgo.com": "duckduckgo",
	"frappe.io": "frappe.io",
	"producthunt.com": "producthunt",
	# Microsoft Teams. A link clicked inside the Teams app arrives from its CDN.
	"teams.public.onecdn.static.microsoft": "teams",
	"teams.microsoft.com": "teams",
	"teams.live.com": "teams",
	"teams.cloud.microsoft": "teams",
}

#: Other spellings of a source name, as a `utm_source` or a stored row carries
#: them. Read at report time too (`analytics.source_sql`), so old rows merge,
#: and so are the `SOURCES` hosts: a host stored raw before its rule landed
#: counts under its name.
ALIASES = {
	"product-hunt": "producthunt",
	"product_hunt": "producthunt",
	"ph": "producthunt",
	"hacker-news": "hackernews",
	"hacker_news": "hackernews",
	"hn": "hackernews",
	"ycombinator": "hackernews",
}

SEARCH = re.compile(r"(^|\.)google\.[a-z.]+$")

#: Sketch's own public addresses. With the site's own names (`own_hosts`) and
#: any host under `OWN_SUFFIXES`, a referrer from one is a move inside Sketch.
OWN_HOSTS = ("sketch.frappe.io",)

#: The hosting's raw addresses (a VM's or a site's own name on Frappe Cloud).
OWN_SUFFIXES = ("frappe.cloud",)

#: Frappe Cloud's admin pages ("login as"), e.g. `admin-vm-1z141zu.bom.frappe.cloud`.
#: Only `admin-*` hosts: other people's sites live under frappe.cloud too.
ADMIN_HOST = re.compile(r"^admin-[a-z0-9-]*\.([a-z0-9-]+\.)*frappe\.cloud$")

#: `utm_source` values that mark a person testing a link. Never counted.
TEST_SOURCES = ("test", "testing")


def track(page: str, prototype: str | None = None) -> None:
	"""Record one visit to `page`, unless it is a bot or a repeat inside the window."""
	try:
		request = getattr(frappe.local, "request", None)
		if request is None or request.method != "GET" or is_bot(request.headers.get("User-Agent")):
			return

		found = context()
		if not found["visitor"] or is_test(request, found) or is_automated():
			return
		# SET NX: the first load inside the window wins, and two loads at once
		# cannot both count.
		cache = frappe.cache()
		if not cache.set(
			cache.make_key(f"sketch-visit|{found['visitor']}|{page}"), 1, ex=DEDUPE_SECONDS, nx=True
		):
			return

		events.record(events.VISIT, prototype=prototype, detail=page, **found)
	except Exception:
		frappe.logger("sketch.events").error("could not record a visit", exc_info=True)


#: The buttons a `sign_in_clicked` row names. Anything else is filed as `other`.
SIGN_IN_PLACES = ("feed_hero", "top_bar", "signed_out", "private_page", "comment", "login")


#: How many `sign_in_clicked` rows one address, and the whole site, may write per 10 minutes. An
#: office shares an address. A loop past these is still sent on to sign in, and writes no row.
CLICKS_PER_CLIENT = 30
CLICKS_PER_SITE = 1000
CLICK_WINDOW = 600


def sign_in_clicked(place: str | None) -> None:
	"""Record one press of a Sign in button, with this visitor's source.

	Called on the server step every Sign in takes before the browser leaves for
	GitHub, so a person who gives up on GitHub's page is still counted. A bot
	following the /login link is not a person pressing a button.
	"""
	try:
		request = getattr(frappe.local, "request", None)
		if request is None or is_bot(request.headers.get("User-Agent")):
			return
		place = place if place in SIGN_IN_PLACES else "other"
		found = context()
		if not found["visitor"] or is_test(request, found) or is_automated():
			return
		if not throttle.allow_client(
			"sign-in-click", client_id(request), CLICKS_PER_CLIENT, CLICKS_PER_SITE, CLICK_WINDOW
		):
			return
		events.record(events.SIGN_IN_CLICKED, user="", detail=place, **found)
	except Exception:
		frappe.logger("sketch.events").error("could not record a sign-in click", exc_info=True)


def context() -> dict:
	"""This request's visitor, first source, referrer and device, minting the
	visitor id and first source on a first visit. Empty outside a request."""
	request = getattr(frappe.local, "request", None)
	if request is None:
		return {}

	visitor = visitor_id(request)
	here = arrival(request)
	first = first_touch(request, here)
	return {
		"visitor": visitor,
		"source": first[0],
		"medium": first[1],
		"campaign": first[2],
		"referrer": here[0] if here and here[0] != DIRECT and not here[3] else None,
		"device": device(request.headers.get("User-Agent")),
	}


def visitor_id(request) -> str | None:
	"""This request's visitor for the day: `daily_id` of its IP and User-Agent,
	or None when there is no salt today (`salts.today`): count nothing then.

	Signed in or not: a signed-in person is also counted by account wherever a
	report does (`user`), and this id keeps the guest they were before signing
	in and the account they became that day as one visitor."""
	found = getattr(frappe.local, LOCAL_VISITOR, None)
	if not found:
		found = daily_id(client_ip(request), request.headers.get("User-Agent") or "")
		setattr(frappe.local, LOCAL_VISITOR, found)
	return found


def daily_id(ip: str, user_agent: str) -> str | None:
	"""hash(day's salt + site + IP + User-Agent), 32 hex characters. The same
	address and browser give the same id all day, and a new one the next."""
	salt = salts.today()
	if not salt:
		return None
	message = "|".join((frappe.local.site or "", ip or "", user_agent or ""))
	return hmac.new(salt.encode(), message.encode(), hashlib.sha256).hexdigest()[:32]


def client_id(request) -> str | None:
	"""This request's client, for a limit that counts per client (`throttle.allow_client`): `daily_id` of
	the IP alone, so one that changes its User-Agent is still one. None when there is no salt today."""
	return daily_id(client_ip(request), "")


def client_ip(request) -> str:
	"""The client's address as Frappe reads it behind its proxy
	(`frappe.auth.HTTPRequest.set_request_ip`: the first X-Forwarded-For entry,
	else the socket's). Held in memory for the hash only."""
	return getattr(frappe.local, "request_ip", None) or getattr(request, "remote_addr", None) or ""


#: Marks a visitor id whose browser said it is automated, for the rest of the day.
AUTOMATED_KEY = "sketch-automated|{}"


def forget_automated() -> None:
	"""This browser reports `navigator.webdriver`: it is driven by a script, not
	a person. Delete what it was counted for today as a visitor and a source, and
	count nothing from it for the rest of the day. It is told from this request's
	own IP and User-Agent, so a caller can only ever drop the visitor it is.

	Only guest counts go: a signed-in person's Viewer opens (the owner's feed
	Came back, `analytics.active_days`) stay, and later ones still count."""
	from frappe.utils import get_datetime, nowdate

	try:
		request = getattr(frappe.local, "request", None)
		visitor = visitor_id(request) if request is not None else None
		if not visitor:
			return
		cache = frappe.cache()
		cache.set(cache.make_key(AUTOMATED_KEY.format(visitor)), 1, ex=24 * 3600)
		since = get_datetime(nowdate())
		frappe.db.delete(
			"Sketch Event",
			{
				"visitor": visitor,
				"event": ("in", (events.VISIT, events.SIGN_IN_CLICKED)),
				"creation": (">=", since),
			},
		)
		frappe.db.delete(
			"Sketch Event",
			{
				"visitor": visitor,
				"event": events.VIEWER_OPEN,
				"user": ("is", "not set"),
				"creation": (">=", since),
			},
		)
	except Exception:
		frappe.logger("sketch.events").error("could not drop an automated visitor", exc_info=True)


def is_automated() -> bool:
	"""True when this request's browser reported automation earlier today."""
	request = getattr(frappe.local, "request", None)
	visitor = visitor_id(request) if request is not None else None
	if not visitor:
		return False
	cache = frappe.cache()
	return bool(cache.get(cache.make_key(AUTOMATED_KEY.format(visitor))))


def arrival(request) -> tuple | None:
	"""(source, medium, campaign, internal) for this load. `internal` is true
	when the visitor moved from one Sketch page to another."""
	args = request.args
	utm = (args.get("utm_source") or "").strip()
	medium = _clean(args.get("utm_medium"))
	campaign = _clean(args.get("utm_campaign"))
	host = referrer_host(request.referrer)
	internal = bool(host) and is_own(host, (request.host or "").split(":")[0].lower())
	if utm:
		return normalise(utm), medium, campaign, False
	if host and ADMIN_HOST.match(host):
		return DIRECT, medium, campaign, False
	if internal:
		return None, None, None, True
	return (normalise(host) if host else DIRECT), medium, campaign, False


def first_touch(request, here: tuple | None) -> tuple:
	"""The visitor's first (source, medium, campaign), set from this load when
	there is none yet. An internal move with no cookie is `unknown`: the cookie
	was cleared or refused, and the real first source is lost."""
	stored = getattr(frappe.local, "sketch_first_touch", None) or request.cookies.get(SOURCE_COOKIE)
	if stored:
		# Werkzeug writes the `|` as %7C and does not decode it on the way back.
		parts = ([*unquote(stored).split("|"), "", ""])[:3]
		found = (_clean(parts[0]) or UNKNOWN, _clean(parts[1]), _clean(parts[2]))
	elif here and not here[3]:
		found = here[:3]
		_set_cookie(SOURCE_COOKIE, "|".join(part or "" for part in found))
	else:
		found = (UNKNOWN, None, None)

	frappe.local.sketch_first_touch = "|".join(part or "" for part in found)
	return found


def first_source() -> str:
	"""The first-touch source of the visitor behind this request, or `unknown`."""
	try:
		request = getattr(frappe.local, "request", None)
		stored = request.cookies.get(SOURCE_COOKIE) if request is not None else None
		return _clean(unquote(stored or "").split("|")[0]) or UNKNOWN
	except Exception:
		return UNKNOWN


def referrer_host(referrer: str | None) -> str:
	"""The bare host of a Referer, lower case, without `www.`. Android apps send
	`android-app://<package>/`, whose package is the host."""
	if not referrer:
		return ""
	try:
		host = (urlsplit(referrer).hostname or "").lower()
	except ValueError:
		return ""
	return host.removeprefix("www.")


def own_hosts() -> set:
	"""This site's own names: `OWN_HOSTS`, the site name and `host_name`'s host."""
	conf = getattr(frappe.local, "conf", None) or {}
	found = {*OWN_HOSTS, getattr(frappe.local, "site", None) or ""}
	for url in (conf.get("host_name"), conf.get("hostname")):
		found.add(referrer_host(url if url and "//" in url else f"//{url or ''}"))
	return {host.removeprefix("www.") for host in found if host}


def is_own(host: str, request_host: str = "") -> bool:
	"""True when `host` is Sketch itself: this request's host, one of the site's
	own names, or a hosting address under `OWN_SUFFIXES`."""
	host = (host or "").strip().lower().removeprefix("www.")
	if not host:
		return False
	if host == request_host.removeprefix("www.") or host in own_hosts():
		return True
	return any(host == suffix or host.endswith("." + suffix) for suffix in OWN_SUFFIXES)


def is_test(request, found: dict) -> bool:
	"""Test traffic: this load or the visitor's first touch carried `utm_source=test`."""
	utm = normalise(request.args.get("utm_source") or "")
	return utm in TEST_SOURCES or found.get("source") in TEST_SOURCES


def normalise(value: str) -> str:
	"""A referrer host or `utm_source` as one short source name."""
	value = (value or "").strip().lower().removeprefix("www.")
	if not value:
		return DIRECT
	if SEARCH.search(value) or value == "google":
		return "google"
	if value in ALIASES:
		return ALIASES[value]
	for host, name in SOURCES.items():
		if value == host or value.endswith("." + host) or value == name:
			return name
	return _clean(value) or DIRECT


def is_bot(user_agent: str | None) -> bool:
	return not user_agent or bool(BOT.search(user_agent))


def device(user_agent: str | None) -> str:
	return "phone" if user_agent and PHONE.search(user_agent) else "desktop"


def stamp_signup(user, method=None) -> None:
	"""`User.before_insert`: carry the first-touch source onto a self-signup.

	Only a signup a Guest made (the OAuth callback runs as Guest): a System
	Manager creating an account in Desk must not stamp their own cookie on it.
	"""
	try:
		if frappe.session.user == "Guest" and not user.get(SOURCE_FIELD):
			user.set(SOURCE_FIELD, first_source())
	except Exception:
		frappe.logger("sketch.events").error("could not stamp the signup source", exc_info=True)


def record_signup(user, method=None) -> None:
	"""`User.after_insert`: one `signed_up` event, its detail the source."""
	try:
		if user.get(SOURCE_FIELD):
			events.record(events.SIGNED_UP, user=user.name, detail=user.get(SOURCE_FIELD), **context())
	except Exception:
		frappe.logger("sketch.events").error("could not record a signup", exc_info=True)


def _clean(value) -> str | None:
	value = re.sub(r"[^a-z0-9._-]", "", (value or "").strip().lower())[:40]
	return value or None


def _set_cookie(name: str, value: str) -> None:
	cookie_manager = getattr(frappe.local, "cookie_manager", None)
	if cookie_manager is not None:
		cookie_manager.set_cookie(name, value, max_age=COOKIE_MAX_AGE, httponly=True, samesite="Lax")
