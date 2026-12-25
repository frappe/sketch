# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Outside requests: the browser reports, one bounded row is kept, nothing leaks.

`sketch.outside_requests` takes posts from anyone, so most cases here are
somebody hostile. The two that matter most: the enforced policy a Prototype gets
has not changed by a byte, and every answer is the same empty 204.
"""

import json
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import analytics, commands, events, outside_requests, signature, throttle
from sketch.tests import utils
from sketch.viewer import SketchViewerRenderer

FILES = {"src/App.vue": "<template><p>hi</p></template>\n"}
ENFORCED = "Content-Security-Policy"
REPORT_ONLY = "Content-Security-Policy-Report-Only"

#: The policy a Prototype's document has always had. This feature must not touch it.
POLICY = "sandbox allow-scripts allow-forms allow-popups; frame-ancestors 'self'"


def body(blocked: str = "https://api.example.com/v1/people?q=secret", directive: str = "connect-src") -> str:
	"""A report as Chromium sends it."""
	return json.dumps(
		{
			"csp-report": {
				"document-uri": "http://sketch/u/someone/private-thing?frame=1",
				"referrer": "",
				"violated-directive": directive,
				"effective-directive": directive,
				"blocked-uri": blocked,
				"script-sample": "const password =",
			}
		}
	)


class TestReadingAReport(IntegrationTestCase):
	"""What a browser sends, and the little of it that is kept."""

	def read(self, *args):
		return outside_requests.read(body(*args).encode())

	def test_only_the_kind_and_the_host_are_kept(self):
		self.assertEqual(self.read(), ("connect", "api.example.com"))

	def test_every_kind_the_browsers_name(self):
		for directive, kind in outside_requests.KINDS.items():
			self.assertEqual(self.read("https://a.example:8443/x", directive), (kind, "a.example"))

	def test_a_websocket_counts_as_a_connection(self):
		self.assertEqual(self.read("wss://live.example.com/socket"), ("connect", "live.example.com"))

	def test_noise_is_dropped(self):
		for blocked in (
			"inline",
			"eval",
			"data",
			"blob",
			"",
			"chrome-extension://abcdef/inject.js",
			"moz-extension://abcdef/inject.js",
			"file:///etc/passwd",
			"https://",
			"https://two words.example/",
			"https://<script>/",
			"https://-bad.example/",
			"https://[::1]/",
			"https://[broken",
			"https://" + "a" * 60 + "." + "b" * 60 + ".example/",
		):
			self.assertIsNone(self.read(blocked), blocked)

	def test_an_unknown_kind_is_dropped(self):
		for directive in ("frame-ancestors", "base-uri", "script-src-attr", "nonsense", ""):
			self.assertIsNone(self.read("https://a.example/", directive), directive)

	def test_a_body_that_is_not_a_report_is_dropped(self):
		for text in (
			b"",
			b"{",
			b"[]",
			b"null",
			b"\xff\xfe",
			b"[" * 60_000,
			b'{"csp-report": 1}',
			b'{"csp-report": {}}',
			b'{"csp-report": {"effective-directive": [], "blocked-uri": "https://a.example"}}',
			b'{"csp-report": {"effective-directive": "connect-src", "blocked-uri": 7}}',
		):
			self.assertIsNone(outside_requests.read(text), text[:40])

	def test_a_huge_body_is_dropped(self):
		self.assertIsNone(self.read("https://a.example/" + "x" * outside_requests.MAX_BYTES))


class TestLimits(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.user = utils.make_user("outlim", "d2toutlim")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.doc = utils.make_prototype(cls.user, "d2t-outlim", files=FILES)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)

	def setUp(self):
		frappe.cache().delete_keys("sketch-throttle")
		self.addCleanup(frappe.cache().delete_keys, "sketch-throttle")

	def earns(
		self, host: str = "a.example", visitor: str = "203.0.113.1", prototype: str | None = None
	) -> bool:
		detail = f"connect {host}"
		return outside_requests.within_limits(prototype or self.doc.name, detail, visitor) == detail

	def test_one_row_a_day_whoever_reports_it(self):
		self.assertTrue(self.earns())
		self.assertFalse(self.earns())
		self.assertFalse(self.earns(visitor="203.0.113.2"))

	def test_a_prototype_has_a_daily_cap(self):
		earned = [
			self.earns(f"h{n}.example", f"203.0.113.{n}")
			for n in range(outside_requests.ROWS_PER_PROTOTYPE + 5)
		]
		self.assertEqual(sum(earned), outside_requests.ROWS_PER_PROTOTYPE)

	def test_running_out_of_rows_is_said_once(self):
		"""Otherwise a page could hide a real host behind 20 made-up ones."""
		earned = [
			outside_requests.within_limits(self.doc.name, f"connect h{n}.example", "203.0.113.1")
			for n in range(outside_requests.ROWS_PER_PROTOTYPE + 5)
		]
		self.assertEqual(
			earned[outside_requests.ROWS_PER_PROTOTYPE :], [outside_requests.FULL, None, None, None, None]
		)

	def test_repeats_do_not_use_up_a_visitors_hour(self):
		for _ in range(outside_requests.REPORTS_PER_VISITOR + 5):
			self.earns("tiles.example")
		self.assertTrue(self.earns("api.example"))

	def test_a_visitor_over_the_limit_cannot_hide_a_host(self):
		"""Their report must not claim the day's row, or nobody else could record it,
		and the refusal itself is said once."""
		for n in range(outside_requests.REPORTS_PER_VISITOR):
			self.earns(f"h{n}.example", prototype="no-such-prototype")
		refused = [
			outside_requests.within_limits(self.doc.name, f"connect {host}", "203.0.113.1")
			for host in ("real.example", "other.example")
		]
		self.assertEqual(refused, [outside_requests.FULL, None])
		self.assertTrue(self.earns("real.example", visitor="203.0.113.2"))

	def test_a_prototype_that_does_not_exist_earns_nothing(self):
		self.assertFalse(self.earns(prototype="no-such-prototype"))

	def test_no_redis_means_no_rows(self):
		"""Without Redis nothing bounds the rows. Every other caller of `throttle` is allowed instead."""
		with patch.object(frappe, "cache", side_effect=ConnectionError):
			self.assertFalse(self.earns())
			self.assertTrue(throttle.allow("d2t", 1, 60))

	def test_a_failed_count_does_not_log_the_visitor(self):
		with (
			patch.object(frappe, "cache", side_effect=ConnectionError),
			patch.object(frappe, "logger") as log,
		):
			self.earns(visitor="203.0.113.9")
		self.assertEqual(log().error.call_args.args, ("throttle outside not counted",))


class TestTheHeader(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.user = utils.make_user("outhead", "d2touthead")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.doc = utils.make_prototype(cls.user, "d2t-outhead", files=FILES, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)

	def headers(self, **params) -> dict:
		with set_user("Guest"):
			frappe.form_dict.update(params)
			renderer = SketchViewerRenderer(path=f"u/{utils.username_of(self.user)}/{self.doc.slug}")
			self.assertTrue(renderer.can_render())
			return renderer.response_headers()

	def test_the_frame_reports_and_its_enforced_policy_has_not_changed(self):
		headers = self.headers(frame="1")
		self.assertEqual(headers[ENFORCED], POLICY)
		self.assertIn("connect-src 'self'", headers[REPORT_ONLY])
		# Neither is valid in a report-only header.
		self.assertNotIn("sandbox", headers[REPORT_ONLY])

	def test_check_does_not_report(self):
		headers = self.headers(**signature.mint(self.doc.name))
		self.assertEqual(headers[ENFORCED], POLICY)
		self.assertNotIn(REPORT_ONLY, headers)

	def test_the_off_switch_drops_the_header(self):
		with patch.dict(frappe.local.conf, {"outside_request_log": 0}):
			self.assertNotIn(REPORT_ONLY, self.headers(frame="1"))

	def test_the_signature_in_it_does_not_open_the_prototype(self):
		"""The Prototype's own code can read this header, so what it carries must be worth nothing else."""
		stamp = signature.mint(self.doc.name, 600, scope=signature.REPORT)
		self.assertTrue(signature.verify(self.doc.name, **stamp, scope=signature.REPORT))
		self.assertFalse(signature.verify(self.doc.name, **stamp))


class TestTheEndpoint(IntegrationTestCase):
	"""The live door. The rows are written by the server, on its own connection."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()
		utils.require_runtime()
		cls.user = utils.make_user("outpost", "d2toutpost")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.public = utils.make_prototype(cls.user, "d2t-outpub", files=FILES, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.public.name)
		cls.private = utils.make_prototype(cls.user, "d2t-outpriv", files=FILES)
		cls.addClassCleanup(utils.drop_prototype, cls.private.name)

	def setUp(self):
		self.forget()
		self.addCleanup(self.forget)

	def forget(self) -> None:
		frappe.cache().delete_keys("sketch-throttle")
		frappe.db.delete("Sketch Event", {"prototype": ("in", (self.public.name, self.private.name))})
		frappe.db.commit()

	def url(self, name: str, ttl: int = 600, scope: str = signature.REPORT) -> str:
		stamp = signature.mint(name, ttl, scope=scope)
		return f"{outside_requests.PATH}?prototype={name}&exp={stamp['exp']}&sig={stamp['sig']}"

	def post(self, url: str, data=None, content_type: str = "application/csp-report", method: str = "POST"):
		response = utils.request(
			method, url, data=body() if data is None else data, headers={"Content-Type": content_type}
		)
		self.assertEqual(response.status_code, 204, response.text[:400])
		self.assertEqual(response.content, b"")
		return response

	def rows(self, name: str) -> list:
		frappe.db.commit()
		return frappe.get_all("Sketch Event", filters={"prototype": name}, fields=["*"])

	def test_a_real_page_reports_through_the_address_in_its_own_header(self):
		path = f"/u/{utils.username_of(self.user)}/{self.public.slug}"
		policy = utils.request("GET", f"{path}?frame=1").headers[REPORT_ONLY]
		self.assertNotIn(REPORT_ONLY, utils.request("GET", path).headers, "the shell must not report")

		self.post(policy.split("report-uri ")[1])
		(row,) = self.rows(self.public.name)
		self.assertEqual((row.event, row.detail), (events.OUTSIDE_REQUEST, "connect api.example.com"))
		for field in ("user", "visitor", "source", "referrer", "medium", "campaign", "device"):
			self.assertIsNone(row[field], field)
		for private in ("secret", "/v1", "someone", "password", "127.0.0.1"):
			self.assertNotIn(private, json.dumps(row, default=str))

	def test_a_private_prototype_needs_its_own_signature(self):
		"""The same answer for a private Prototype, one that is not there, and a real report."""
		self.post(self.url(self.private.name).split("&sig=")[0])
		self.post(self.url(self.private.name).replace(self.private.name, self.public.name))
		self.post(self.url(self.private.name, scope=signature.VIEW))
		self.post(self.url(self.private.name, ttl=-60))
		self.assertEqual(self.rows(self.private.name) + self.rows(self.public.name), [])

		good = self.post(self.url(self.private.name))
		missing = self.post(self.url("no-such-prototype"))
		self.assertEqual(len(self.rows(self.private.name)), 1)
		self.assertEqual(self.rows("no-such-prototype"), [])
		self.assertEqual(set(good.headers), set(missing.headers))

	def test_a_request_to_sketch_itself_is_not_an_outside_request(self):
		self.post(self.url(self.public.name), body(f"https://{utils.site_host()}/api/method/ping"))
		self.assertEqual(self.rows(self.public.name), [])

	def test_junk_gets_the_same_answer_and_no_row(self):
		url = self.url(self.public.name)
		self.post(url, "{", "application/csp-report")
		# Frappe itself refuses these two, before any hook of this app runs.
		self.post(url, "{", "application/json")
		self.post(url, "3", "application/reports+json")
		self.post(url, "a=1", "application/x-www-form-urlencoded")
		self.post(url, "x" * (outside_requests.MAX_BYTES + 1))
		for method in ("GET", "PUT", "DELETE", "OPTIONS"):
			self.post(url, method=method)
		self.assertEqual(self.rows(self.public.name), [])

	def test_a_loop_of_made_up_hosts_is_bounded(self):
		url = self.url(self.public.name)
		for n in range(outside_requests.ROWS_PER_PROTOTYPE + 10):
			self.post(url, body(f"https://h{n}.example/"))
		rows = self.rows(self.public.name)
		self.assertEqual(len(rows), outside_requests.ROWS_PER_PROTOTYPE + 1)
		self.assertIn(outside_requests.FULL, str(rows))


class TestTheOffSwitch(IntegrationTestCase):
	def test_the_endpoint_ignores_everything(self):
		stamp = signature.mint("anything", 600, scope=signature.REPORT)
		request = frappe._dict(method="POST", args={"prototype": "anything", **stamp})
		with (
			patch.dict(frappe.local.conf, {"outside_request_log": 0}),
			patch.object(outside_requests, "read") as read,
		):
			outside_requests.take(request)
		read.assert_not_called()


class TestTheReport(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.user = utils.make_user("outrep", "d2toutrep")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.docs = [utils.make_prototype(cls.user, f"d2t-outrep-{n}", files=FILES) for n in (1, 2)]
		for doc in cls.docs:
			cls.addClassCleanup(utils.drop_prototype, doc.name)

	def setUp(self):
		# A leftover buffer from another case would be flushed into this one.
		events._buffer()[:] = []

	def record(self, prototype: str, detail: str, days_ago: int = 0) -> None:
		events.record(events.OUTSIDE_REQUEST, user="", prototype=prototype, detail=detail)
		events.flush()
		row = frappe.get_last_doc("Sketch Event", {"prototype": prototype, "detail": detail})
		self.addCleanup(frappe.db.delete, "Sketch Event", {"name": row.name})
		row.db_set("creation", frappe.utils.add_days(frappe.utils.now_datetime(), -days_ago))

	def test_hosts_are_listed_with_their_prototypes_most_used_first(self):
		one, two = self.docs
		for doc in (one, one, two):
			self.record(doc.name, "script d2t-cdn.example")
		self.record(one.name, "connect d2t-api.example")
		self.record("d2t-gone", "font d2t-font.example")
		self.record(two.name, "connect d2t-old.example", days_ago=20)

		username = utils.username_of(self.user)
		urls = [f"/u/{username}/{doc.slug}" for doc in self.docs]
		found = [row for row in analytics.outside_requests(analytics.since_days(14)) if "d2t-" in row[1]]
		self.assertEqual(found[0], ("script", "d2t-cdn.example", urls))
		self.assertIn(("connect", "d2t-api.example", urls[:1]), found)
		self.assertIn(("font", "d2t-font.example", ["deleted: d2t-gone"]), found)
		self.assertEqual(len(found), 3)

		self.assertNotIn("d2t-", str(analytics.activity(analytics.since_days(14))))

		text = commands.outside_report(14)
		self.assertIn("d2t-cdn.example, script", text)
		self.assertIn(urls[1], text)
		self.assertNotIn("d2t-old.example", text)

	def test_an_empty_report_says_so(self):
		with patch.object(analytics, "outside_requests", return_value=[]):
			self.assertIn("nothing recorded", commands.outside_report(14))
