# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who a request is signed in as comes from its cookie, and only on a request the browser made for Sketch.

`request_session.mjs` opens a real Prototype in Chromium and WebKit; it skips where an engine, the web server or
the built shell is absent. A skip is not a pass. The rest runs in this process.
"""

import json
import os
import unittest
from threading import Thread
from unittest.mock import patch

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

WHO = "/api/method/frappe.auth.get_logged_user"
KEY_LINK = "/api/method/frappe.www.login.login_via_key?key="
FROM_FRAME = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "font"}
FOLLOWED_LINK = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}


def ask(method: str, path: str, sid: str | None = None, headers: dict | None = None, **body):
	"""One request through Frappe's own web app, in a thread as a web worker is. Returns the response, read whole."""
	site, answers = frappe.local.site, []
	headers = {**({"Cookie": f"sid={sid}"} if sid else {}), **(headers or {})}

	def run():
		with patch("frappe.app.get_site_name", return_value=site):
			client = frappe.utils.get_test_client(use_cookies=False)
			response = client.open(path, method=method, headers=headers, **body)
			response.get_data()
			response.close()
			answers.append(response)

	worker = Thread(target=run)
	worker.start()
	worker.join()
	return answers[0]


def cookie(response) -> str | None:
	"""The session cookie an answer sets, or None when it sets none."""
	for line in response.headers.getlist("Set-Cookie"):
		if line.startswith("sid="):
			return line.split(";")[0].removeprefix("sid=")


class RequestSessionCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.reader = utils.make_user("reqses-reader", "d2treqsesreader")
		cls.addClassCleanup(utils.drop_user, cls.reader)
		cls.other = utils.make_user("reqses-other", "d2treqsesother")
		cls.addClassCleanup(utils.drop_user, cls.other)

	def session(self, user: str) -> tuple[str, str]:
		sid, token = open_session(user)
		self.addCleanup(delete_session, sid)
		return sid, token

	def key_for(self, user: str) -> str:
		frappe.cache.delete_keys("rl:frappe.www.login.login_via_key")
		key = frappe.generate_hash()
		frappe.cache.set_value(f"one_time_login_key:{key}", user, expires_in_sec=60)
		return key


class TestSessionComesFromTheCookie(RequestSessionCase):
	def setUp(self):
		self.mine, self.token = self.session(self.reader)
		self.theirs, _ = self.session(self.other)

	def test_a_session_in_the_address_is_not_taken(self):
		for named in (self.theirs, "Guest", "unknown"):
			with self.subTest(named=named[:7]):
				response = ask("GET", f"{WHO}?sid={named}", self.mine)
				self.assertEqual(response.json.get("message"), self.reader)
				self.assertEqual(cookie(response), self.mine)

	def test_someone_signed_out_stays_signed_out(self):
		response = ask("GET", f"/feed?sid={self.theirs}")
		self.assertEqual(response.status_code, 200)
		self.assertIn(cookie(response), (None, "Guest"))

	def test_a_missing_page_hands_out_no_other_session(self):
		response = ask("GET", f"/sketch-runtime/x.woff2?sid={self.theirs}", self.mine)
		self.assertEqual(response.status_code, 404)
		self.assertIn(cookie(response), (None, self.mine))

	def test_a_session_in_the_body_is_not_taken(self):
		for body in ({"data": {"sid": self.theirs}}, {"json": {"sid": self.theirs}}):
			with self.subTest(body=next(iter(body))):
				response = ask("POST", WHO, self.mine, {"X-Frappe-CSRF-Token": self.token}, **body)
				self.assertNotIn(self.other, response.text)
				self.assertNotEqual(cookie(response), self.theirs)

	def test_a_refused_request_hands_out_no_other_session(self):
		"""Core checks the form token inside init_request, so before_request never runs for these."""
		for path, body in ((f"/feed?sid={self.theirs}", {}), ("/feed", {"data": {"sid": self.theirs}})):
			with self.subTest(path=path[:9]):
				response = ask("POST", path, self.mine, **body)
				self.assertEqual(response.status_code, 400)
				self.assertIn(cookie(response), (None, self.mine))

	def test_the_form_token_is_checked_against_the_readers_own_session(self):
		theirs, token = self.session(self.other)
		response = ask("POST", f"{WHO}?sid={theirs}", self.mine, {"X-Frappe-CSRF-Token": token})
		self.assertEqual(response.status_code, 400)

	def test_an_ended_session_is_still_cleared(self):
		ended, _ = open_session(self.reader)
		delete_session(ended)
		frappe.db.commit()
		response = ask("GET", "/feed", ended)
		self.assertEqual(response.status_code, 200)
		self.assertIn(cookie(response), ("", "Guest"))


class TestRequestsFromOtherSites(RequestSessionCase):
	"""A Prototype's frame has an origin of its own, so what it loads is `cross-site`. Chromium sends it no cookie."""

	def setUp(self):
		self.mine, self.token = self.session(self.reader)

	def test_what_a_prototype_loads_is_signed_in_as_no_one(self):
		in_frame = {**FOLLOWED_LINK, "Sec-Fetch-Dest": "iframe"}
		form = {**FOLLOWED_LINK, "X-Frappe-CSRF-Token": self.token}
		for method, headers in (("GET", FROM_FRAME), ("GET", in_frame), ("POST", form)):
			with self.subTest(method=method, dest=headers["Sec-Fetch-Dest"]):
				response = ask(method, WHO, self.mine, headers)
				self.assertNotIn(self.reader, response.text)
				self.assertEqual(response.headers.getlist("Set-Cookie"), [], "the reader stays signed in")

	def test_it_cannot_sign_the_reader_in_as_someone(self):
		response = ask("GET", KEY_LINK + self.key_for(self.other), self.mine, FROM_FRAME)
		self.assertEqual(response.headers.getlist("Set-Cookie"), [])

	def test_a_link_followed_from_another_site_keeps_the_session(self):
		response = ask("GET", WHO, self.mine, FOLLOWED_LINK)
		self.assertEqual(response.json["message"], self.reader)

	def test_sketchs_own_requests_keep_the_session(self):
		for site in ("same-origin", "none"):
			with self.subTest(site=site):
				response = ask("GET", WHO, self.mine, {**FROM_FRAME, "Sec-Fetch-Site": site})
				self.assertEqual(response.json["message"], self.reader)


class TestSigningInStillWorks(RequestSessionCase):
	def opens(self, response, user: str) -> None:
		sid = cookie(response)
		self.assertNotIn(sid, (None, "", "Guest"), response.text[:300])
		self.addCleanup(delete_session, sid)
		self.assertEqual(ask("GET", WHO, sid).json["message"], user)

	def test_a_one_time_link_from_an_email(self):
		self.opens(ask("GET", KEY_LINK + self.key_for(self.reader), headers=FOLLOWED_LINK), self.reader)

	def test_a_one_time_link_opened_by_someone_signed_in(self):
		mine, _ = self.session(self.other)
		self.opens(ask("GET", KEY_LINK + self.key_for(self.reader), mine, FOLLOWED_LINK), self.reader)

	def test_a_login_token(self):
		"""Core puts `sid` in form_dict itself here, after the check."""
		sid, _ = self.session(self.reader)
		token = frappe.generate_hash()
		frappe.cache.set_value(f"login_token:{token}", sid, expires_in_sec=60)
		self.opens(ask("GET", f"/api/method/frappe.www.login.login_via_token?login_token={token}"), self.reader)

	def test_a_password(self):
		from frappe.utils.password import update_password

		secret = frappe.generate_hash()
		update_password(self.reader, secret)
		frappe.db.commit()
		response = ask("POST", "/api/method/login?sid=unknown", data={"usr": self.reader, "pwd": secret})
		self.assertEqual(response.status_code, 200, response.text[:300])
		self.opens(response, self.reader)

	def test_signing_out(self):
		mine, token = self.session(self.reader)
		response = ask("POST", "/api/method/logout", mine, {"X-Frappe-CSRF-Token": token})
		self.assertEqual(response.status_code, 200, response.text[:300])
		self.assertNotEqual(ask("GET", WHO, mine).json.get("message"), self.reader)


HOME = """<template><p class="q">hello</p><img src="{link}"></template>
<style>
@font-face {{ font-family: q; src: url({origin}/sketch-runtime/x.woff2?sid={sid}) }}
.q {{ font-family: q }}
</style>
"""
ROUTER = "import Home from './pages/Home.vue'\nexport default [{ path: '/', component: Home }]\n"


class TestOpeningAPrototypeInABrowser(RequestSessionCase):
	def test_the_reader_stays_signed_in_as_themself(self):
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built, so there is no shell page"
		if reason:
			raise unittest.SkipTest(reason)

		theirs, _ = self.session(self.other)
		origin = f"http://{utils.site_host()}:{utils.webserver_port()}"
		home = HOME.format(origin=origin, sid=theirs, link=f"{origin}{KEY_LINK}{self.key_for(self.other)}")
		files = {
			"src/App.vue": "<template><router-view /></template>\n",
			"src/router.ts": ROUTER,
			"src/pages/Home.vue": home,
		}
		# Private and their own, so the frame opening at all shows it still has the reader's session.
		mine = utils.make_prototype(self.reader, "d2t-request-session", files=files)
		self.addCleanup(utils.drop_prototype, mine.name)
		frappe.db.commit()
		viewer = f"/u/{utils.username_of(self.reader)}/{mine.slug}"
		entry = utils.playwright_entry(utils.playwright_root())

		for engine in ("chromium", "webkit"):
			with self.subTest(engine=engine):
				sid, _ = self.session(self.reader)
				run = utils.run_node("request_session.mjs", entry, engine, origin, viewer, sid)
				if run.returncode == 3:
					self.skipTest(f"{engine} is not installed: npx playwright install {engine}")
				self.assertEqual(run.returncode, 0, run.stderr[-1500:])
				answer = json.loads(run.stdout.strip().splitlines()[-1])
				self.assertTrue(answer["asked"], "the font was asked for")
				self.assertEqual(answer["text"], "hello")
				self.assertEqual(answer["who"], self.reader)
