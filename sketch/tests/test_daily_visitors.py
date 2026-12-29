# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Guest visitors are counted the way Plausible counts them.

- A visitor is hash(day's salt + site + IP + User-Agent), with no cookie, so a
  tool that keeps no cookies is one visitor, not one per page load.
- The salt is one per day and yesterday's is deleted (`sketch.salts`).
- A Frappe Cloud admin page ("login as") is a direct visit, not a source.
- A browser that reports `navigator.webdriver` is dropped for the day.
- A loop on the Sign in button writes a bounded number of rows.
"""

import os
import secrets
import shutil
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_datetime, getdate, now_datetime
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from sketch import analytics, events, salts, throttle, viewer, visits
from sketch.mcp import http
from sketch.tests import utils

DESKTOP = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
#: A documentation address (RFC 5737): no real visitor has it.
IP = "203.0.113.9"


class SaltFolder(IntegrationTestCase):
	"""Each case gets its own salt folder, so a test that moves the day never
	touches the salt the running web server reads."""

	def setUp(self):
		folder = f"visit_salts_test_{secrets.token_hex(4)}"
		self.addCleanup(shutil.rmtree, frappe.get_site_path(folder), True)
		patcher = patch.object(salts, "FOLDER", folder)
		patcher.start()
		self.addCleanup(patcher.stop)
		salts._known.clear()
		self.addCleanup(salts._known.clear)
		salts._warned.clear()
		self.addCleanup(salts._warned.clear)

	def on(self, day: str):
		return patch("frappe.utils.nowdate", return_value=day)


class TestDailyId(SaltFolder):
	def test_one_address_and_browser_is_one_id_all_day(self):
		self.assertEqual(visits.daily_id(IP, DESKTOP), visits.daily_id(IP, DESKTOP))

	def test_another_browser_or_address_is_another_id(self):
		self.assertNotEqual(visits.daily_id(IP, DESKTOP), visits.daily_id(IP, PHONE))
		self.assertNotEqual(visits.daily_id(IP, DESKTOP), visits.daily_id("203.0.113.10", DESKTOP))

	def test_the_next_day_is_another_id(self):
		with self.on("2026-12-21"):
			monday = visits.daily_id(IP, DESKTOP)
		with self.on("2026-12-22"):
			tuesday = visits.daily_id(IP, DESKTOP)
		self.assertNotEqual(monday, tuesday)

	def test_the_id_fits_the_visitor_field(self):
		self.assertRegex(visits.daily_id(IP, DESKTOP), r"^[a-f0-9]{32}$")
		self.assertRegex(visits.daily_id("", ""), r"^[a-f0-9]{32}$")

	def test_yesterdays_salt_is_deleted_and_the_day_keeps_one(self):
		with self.on("2026-12-21"):
			first = salts.today()
			salts._known.clear()
			self.assertEqual(salts.today(), first, "a second worker reads the same salt")
		with self.on("2026-12-22"):
			salts.today()
		folder = frappe.get_site_path(salts.FOLDER)
		self.assertEqual(os.listdir(folder), ["2026-12-22"])
		self.assertRegex(salts._read(os.path.join(folder, "2026-12-22")), r"^[a-f0-9]{32}$")
		# The daily job leaves only today's, even with nobody visiting.
		open(os.path.join(folder, "2026-12-20"), "w").write("x" * 32)
		with self.on("2026-12-22"):
			salts.clean()
		self.assertEqual(os.listdir(folder), ["2026-12-22"])


class TestNoSalt(SaltFolder):
	"""With no usable salt nothing is counted, and nothing breaks or waits."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("dv-nosalt", "d2tdvnosalt")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-dv-nosalt", is_public=True)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		events._buffer()[:] = []
		self.addCleanup(lambda: events._buffer().clear())
		for name in ("request", "request_ip", "form_dict"):
			self.addCleanup(setattr, frappe.local, name, getattr(frappe.local, name, None))
		frappe.local.form_dict = frappe._dict()
		frappe.cache().delete_keys("sketch-visit")
		self.folder = frappe.get_site_path(salts.FOLDER)
		os.makedirs(self.folder)

	def load_everything(self):
		"""Two guest loads of every counting entry point. None may raise, and
		the missing salt is logged once, not per request."""
		with patch.object(frappe, "logger") as logger:
			for _ in range(2):
				fake_request(DESKTOP)
				renderer = viewer.SketchViewerRenderer(path="x")
				renderer.doc = self.doc
				renderer.count_open()
				visits.track("feed")
				visits.sign_in_clicked("top_bar")
				visits.forget_automated()
				self.assertFalse(visits.is_automated())
		self.assertEqual(events._buffer(), [])
		self.assertEqual(logger.return_value.error.call_count, 1, logger.return_value.error.call_args_list)
		self.assertNotIn(IP, str(logger.mock_calls))

	def test_an_empty_salt_file_counts_nothing(self):
		with self.on("2026-12-21"):
			open(os.path.join(self.folder, "2026-12-21"), "w").close()
			self.load_everything()
			self.assertIsNone(salts.today())

	def test_the_owner_is_still_counted_with_an_empty_salt(self):
		"""Owner opens feed Came back: no salt drops the visitor id, not the open."""
		frappe.set_user(self.owner)
		with self.on("2026-12-21"):
			open(os.path.join(self.folder, "2026-12-21"), "w").close()
			fake_request(DESKTOP)
			renderer = viewer.SketchViewerRenderer(path="x")
			renderer.doc, renderer.is_owner = self.doc, True
			renderer.count_open()
		opens = [row for row in events._buffer() if row["event"] == events.VIEWER_OPEN]
		self.assertEqual(
			[(row["user"], row["detail"], row["visitor"]) for row in opens], [(self.owner, "owner", None)]
		)

	def test_an_old_salt_that_cannot_be_deleted_keeps_todays(self):
		# A folder in an old salt's place: removing it fails with an OSError.
		os.makedirs(os.path.join(self.folder, "2026-12-20", "x"))
		with patch.object(frappe, "logger") as logger, self.on("2026-12-21"):
			self.assertRegex(salts.today() or "", r"^[a-f0-9]{32}$")
		self.assertEqual(logger.return_value.error.call_count, 1)
		self.assertIn("could not delete the old visit salt", str(logger.mock_calls))

	def test_a_folder_that_cannot_be_written_counts_nothing(self):
		os.chmod(self.folder, 0o500)
		self.addCleanup(os.chmod, self.folder, 0o700)
		with self.on("2026-12-21"):
			self.load_everything()
		self.assertEqual(os.listdir(self.folder), [])


def fake_request(agent: str, ip: str = IP, referrer: str | None = None) -> None:
	"""One page load with no cookie at all, as a tool that keeps none sends it."""
	headers = {"User-Agent": agent}
	if referrer:
		headers["Referer"] = referrer
	frappe.local.request = Request(
		EnvironBuilder(path="/u/x/y", headers=headers, base_url="http://d2tdv.example").get_environ()
	)
	frappe.local.request_ip = ip
	for name in ("sketch_first_touch", visits.LOCAL_VISITOR):
		if hasattr(frappe.local, name):
			delattr(frappe.local, name)


class RequestCase(SaltFolder):
	def setUp(self):
		super().setUp()
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		events._buffer()[:] = []
		self.addCleanup(lambda: events._buffer().clear())
		for name in ("request", "request_ip"):
			self.addCleanup(setattr, frappe.local, name, getattr(frappe.local, name, None))
		frappe.cache().delete_keys("sketch-visit")
		frappe.cache().delete_keys("sketch-automated")

	def plant_buffer(self) -> None:
		"""Write the buffered rows, and remove them after the case."""
		names = []
		for row in events._buffer():
			names.append(frappe.get_doc(row).insert(ignore_permissions=True).name)
		events._buffer().clear()
		self.addCleanup(frappe.db.delete, "Sketch Event", {"name": ("in", names or [""])})


class TestAddressIsNotKept(RequestCase):
	"""A limit per client counts in the cache, and logs its key when the cache fails: neither holds the address."""

	def setUp(self):
		super().setUp()
		frappe.cache().delete_keys("sketch-throttle")

	def refuse_and_click(self) -> None:
		fake_request(DESKTOP)
		visits.sign_in_clicked("top_bar")
		http.error_response("no_credentials")

	def test_no_key_holds_it(self):
		with patch.object(throttle, "allow", return_value=True) as allow:
			self.refuse_and_click()
		self.assertEqual(allow.call_count, 4)
		self.assertNotIn(IP, str(allow.mock_calls))

	def test_no_log_line_holds_it(self):
		with (
			patch.object(type(frappe.cache()), "incrby", side_effect=ConnectionError("down")),
			patch.object(frappe, "logger") as logger,
		):
			self.refuse_and_click()
		self.assertIn("not counted", str(logger.mock_calls))
		self.assertNotIn(IP, str(logger.mock_calls))

	def test_a_client_is_one_whatever_its_browser(self):
		for _ in range(http.AUTH_FAILED_ROWS_PER_CLIENT):
			fake_request(DESKTOP)
			http.error_response("no_credentials")
		fake_request(PHONE)
		http.error_response("no_credentials")
		self.assertEqual(len(events._buffer()), http.AUTH_FAILED_ROWS_PER_CLIENT)

		fake_request(DESKTOP, ip="203.0.113.10")
		http.error_response("no_credentials")
		self.assertEqual(len(events._buffer()), http.AUTH_FAILED_ROWS_PER_CLIENT + 1)

	def test_with_no_salt_the_limit_is_the_sites(self):
		"""Nobody can be told apart then, so nobody uses up another's share."""
		with patch.object(salts, "today", return_value=None):
			for _ in range(http.AUTH_FAILED_ROWS_PER_SITE + 5):
				fake_request(DESKTOP)
				self.assertEqual(http.error_response("no_credentials").status_code, 401)
		self.assertEqual(len(events._buffer()), http.AUTH_FAILED_ROWS_PER_SITE)


class TestSignInClicks(RequestCase):
	def test_a_loop_writes_a_bounded_number_of_rows(self):
		frappe.cache().delete_keys("sketch-throttle")
		with patch.object(throttle.time, "time", return_value=1_800_000_000):
			for _ in range(visits.CLICKS_PER_CLIENT + 10):
				fake_request(DESKTOP)
				visits.sign_in_clicked("top_bar")
		self.assertEqual(len(events._buffer()), visits.CLICKS_PER_CLIENT)


class TestBurstReplay(RequestCase):
	"""The live export: 128 loads of one public Prototype on one day, from one
	address, in two browsers, each load with a fresh cookie. Counted by cookie
	that was 128 visitors and 128 unique viewers; it is 2 and 2."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.owner = utils.make_user("dv-owner", "d2tdvowner")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-dv-burst", is_public=True)
		frappe.db.commit()

	def test_128_cookie_less_loads_in_two_browsers_are_two_visitors(self):
		for index in range(128):
			fake_request(DESKTOP if index % 2 else PHONE)
			# Each load drew a new cookie id; none comes back, so none is sent.
			visits.track("viewer", prototype=self.doc.name)
			events.record(events.VIEWER_OPEN, prototype=self.doc.name, detail="public", **visits.context())
		self.plant_buffer()

		since = get_datetime(getdate())
		row = next(row for row in analytics.top_viewed(since, 50) if row.title == self.doc.title)
		self.assertEqual((row.opens, row.viewers), (128, 2))
		visitors = frappe.db.sql(
			"SELECT COUNT(DISTINCT visitor), COUNT(*) FROM `tabSketch Event` WHERE event = %s AND prototype = %s",
			(events.VISIT, self.doc.name),
		)[0]
		# Two visitors, and one visit row each: a reload inside the window is the same visit.
		self.assertEqual(tuple(visitors), (2, 2))


class TestAdminReferrer(RequestCase):
	ADMIN = "https://admin-vm-1z141zu.bom.frappe.cloud/app/login-as"

	def test_a_frappe_cloud_admin_page_is_direct(self):
		fake_request(DESKTOP, referrer=self.ADMIN)
		found = visits.context()
		self.assertEqual((found["source"], found["referrer"]), (visits.DIRECT, None))

	def test_only_admin_hosts_and_only_under_frappe_cloud(self):
		self.assertTrue(visits.ADMIN_HOST.match("admin-vm-1z141zu.bom.frappe.cloud"))
		self.assertTrue(visits.ADMIN_HOST.match("admin-x.frappe.cloud"))
		for host in (
			"someone.frappe.cloud",
			"myadmin-x.frappe.cloud",
			"admin-x.frappe.cloud.evil.com",
			"admin-x.example.com",
		):
			with self.subTest(host=host):
				self.assertFalse(visits.ADMIN_HOST.match(host))

	def test_a_stored_admin_row_counts_as_direct(self):
		today = get_datetime(getdate())
		before = {row["source"]: row["visitors"] for row in analytics.sources(today)}
		doc = frappe.get_doc(
			{
				"doctype": "Sketch Event",
				"event": events.VISIT,
				"detail": "feed",
				"visitor": "d2tdv" + secrets.token_hex(6),
				"source": "admin-vm-1z141zu.bom.frappe.cloud",
			}
		).insert(ignore_permissions=True)
		self.addCleanup(frappe.db.delete, "Sketch Event", {"name": doc.name})
		after = {row["source"]: row["visitors"] for row in analytics.sources(today)}
		self.assertEqual(after["direct"] - before.get("direct", 0), 1)
		self.assertNotIn("admin-vm-1z141zu.bom.frappe.cloud", after)
		# Every other frappe.cloud host is still Sketch's own address: Not known.
		self.assertEqual(analytics.source_sql("'x.bom.frappe.cloud'").count("admin-"), 1)


class TestAutomated(RequestCase):
	def test_a_webdriver_browser_is_dropped_for_the_day(self):
		fake_request(DESKTOP)
		visits.track("feed")
		self.plant_buffer()
		visitor = visits.daily_id(IP, DESKTOP)
		self.assertTrue(frappe.db.exists("Sketch Event", {"visitor": visitor, "event": events.VISIT}))

		# Its page said `navigator.webdriver`: today's rows go, and nothing more is counted.
		visits.forget_automated()
		self.assertFalse(frappe.db.exists("Sketch Event", {"visitor": visitor}))
		fake_request(DESKTOP)
		visits.track("changelog")
		visits.sign_in_clicked("top_bar")
		self.assertEqual(events._buffer(), [])

		# Another browser on the same address is still a person.
		fake_request(PHONE)
		visits.track("feed")
		self.assertEqual(len(events._buffer()), 1)

	def test_it_reaches_only_todays_rows_of_its_own_id(self):
		visitor = visits.daily_id(IP, DESKTOP)
		old = frappe.get_doc(
			{"doctype": "Sketch Event", "event": events.VISIT, "detail": "feed", "visitor": visitor}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Sketch Event", old.name, "creation", add_days(now_datetime(), -2))
		self.addCleanup(frappe.db.delete, "Sketch Event", {"name": old.name})
		fake_request(DESKTOP)
		visits.forget_automated()
		self.assertTrue(frappe.db.exists("Sketch Event", old.name))

	def test_a_signed_in_owner_keeps_their_viewer_opens(self):
		"""Marking a browser automated drops guest counts only. The owner's
		Viewer opens feed Came back, so they stay, and later ones still count."""
		frappe.set_user("Administrator")
		owner = utils.make_user("dv-auto", "d2tdvauto")
		self.addCleanup(utils.drop_user, owner)
		doc = utils.make_prototype(owner, "d2t-dv-auto", is_public=True)
		self.addCleanup(setattr, frappe.local, "form_dict", frappe.local.form_dict)
		frappe.local.form_dict = frappe._dict()

		def open_as(user):
			fake_request(DESKTOP)
			frappe.set_user(user)
			renderer = viewer.SketchViewerRenderer(path="x")
			renderer.doc, renderer.is_owner = doc, user == owner
			renderer.count_open()

		def opens():
			return [
				(row["user"], row["detail"]) for row in events._buffer() if row["event"] == events.VIEWER_OPEN
			]

		open_as(owner)
		open_as("Guest")
		self.assertEqual(opens(), [(owner, "owner"), (None, "public")])
		self.plant_buffer()

		# The owner's own browser reports automation while signed in.
		fake_request(DESKTOP)
		frappe.set_user(owner)
		visits.forget_automated()
		kept = frappe.get_all(
			"Sketch Event",
			filters={"event": events.VIEWER_OPEN, "prototype": doc.name},
			fields=["user", "detail"],
		)
		self.assertEqual([(row.user, row.detail) for row in kept], [(owner, "owner")])

		# Later the same day: the owner still counts, a guest in that browser does not.
		open_as(owner)
		open_as("Guest")
		self.assertEqual(opens(), [(owner, "owner")])

	def test_the_endpoint_answers_a_guest_post(self):
		utils.require_webserver()
		agent = f"{DESKTOP} d2tdv/{secrets.token_hex(4)}"
		self.assertEqual(utils.request("GET", "/feed", headers={"User-Agent": agent}).status_code, 200)
		response = utils.request(
			"POST", "/api/method/sketch.api.automated_visit", headers={"User-Agent": agent}
		)
		self.assertEqual(response.status_code, 200, response.text[:300])
		# The live server keeps its own salt folder; ask it nothing more than that
		# the call went through. The rows it drops are the unit cases above.
