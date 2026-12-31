# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A page on another site cannot sign a visitor in to an account of its author's.

It has a live code for its own address, and posts both to `sketch.sign_in.verify_code`. Whole requests by every URL
and kind of body first, and then a real page in Chromium and WebKit (`other_site_sign_in.mjs`).
"""

import json
from unittest.mock import patch
from urllib.parse import urlencode

import frappe
from frappe.tests import IntegrationTestCase

from sketch import sign_in
from sketch.tests import utils
from sketch.tests.test_github_link import Browser

METHOD = "sketch.sign_in.verify_code"
FORM = "application/x-www-form-urlencoded"
URLS = (
	f"/api/method/{METHOD}",
	f"/api/v1/method/{METHOD}",
	f"/api/v2/method/{METHOD}",
	*([f"/?cmd={METHOD}", f"/login?cmd={METHOD}"] if utils.RUNS_CMD else []),
)


class TestOtherSiteSignIn(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.sent = {}
		keep = patch.object(
			sign_in, "_send_email", side_effect=lambda email, code, _words: self.sent.update({email: code})
		)
		keep.start()
		self.addCleanup(keep.stop)

	def account_with_code(self, label: str) -> tuple[str, str]:
		"""An account, and the live code its owner has just asked for."""
		email = f"{utils.PREFIX}-elsewhere-{label}-{frappe.generate_hash(length=6)}@example.com"
		self.addCleanup(self.drop, email)
		sign_in._make_user(email)
		sign_in.issue_code(email)
		frappe.db.commit()
		return email, self.sent[email]

	def drop(self, email: str) -> None:
		frappe.set_user("Administrator")
		utils.drop_user(email)
		frappe.cache.delete_keys(f"sketch-sign-in|*|{email}")

	def assert_untouched(self, email: str) -> None:
		"""Nobody is in, the code is still there, and no try is counted."""
		frappe.db.commit()
		self.assertEqual(frappe.db.count("Sessions", {"user": email}), 0)
		self.assertTrue(frappe.cache.get_value(sign_in._key("code", email)))
		self.assertFalse(frappe.cache.exists(sign_in._key("tries", email)))

	def test_only_a_json_body_enters_a_code_by_any_url(self):
		email, code = self.account_with_code("urls")
		body = {"email": email, "code": code}
		text, query = json.dumps(body), urlencode(body)
		bodies = {
			"a form": {"data": body, "content_type": FORM},
			"a form with a file": {"data": body, "content_type": "multipart/form-data"},
			"JSON called text": {"data": text, "content_type": "text/plain"},
			"text that mentions JSON": {"data": text, "content_type": "text/plain; application/json"},
			"JSON with no type": {"data": text},
			"nothing": {},
			"nothing, called a form": {"content_type": FORM},
			"nothing, called JSON": {"content_type": "application/json"},
		}
		with patch.object(sign_in, "throttle") as counted:
			for url in URLS:
				for asked in ("", query):
					for kind, body in bodies.items():
						with self.subTest(url=url, query=bool(asked), body=kind):
							browser = Browser()
							path = f"{url}{'&' if '?' in url else '?'}{asked}" if asked else url
							response = browser.request("POST", path, **body)
							self.assertGreaterEqual(response.status_code, 400, response.text[:300])
							self.assertIn(browser.cookie("user_id"), ("", "Guest"))
							self.assert_untouched(email)
			counted.allow.assert_not_called()

	def test_a_get_never_enters_one(self):
		email, code = self.account_with_code("get")
		for url in URLS:
			path = f"{url}{'&' if '?' in url else '?'}{urlencode({'email': email, 'code': code})}"
			with self.subTest(url=url):
				self.assertEqual(Browser().request("GET", path).status_code, 403)
				self.assert_untouched(email)

	def test_the_page_and_a_charset_still_work(self):
		for kind in ("application/json", "application/json; charset=utf-8"):
			with self.subTest(kind=kind):
				email, code = self.account_with_code("json")
				browser = Browser()
				body = json.dumps({"email": email, "code": code})
				response = browser.request("POST", URLS[0], data=body, content_type=kind)
				self.assertEqual(response.status_code, 200, response.text[:300])
				self.assertEqual(browser.cookie("user_id"), email)

	def test_a_real_page_on_another_site(self):
		if reason := utils.node_reason() or utils.webserver_reason():
			self.skipTest(reason)

		accounts = [self.account_with_code(name) for name in ("chromium", "webkit")]
		run = utils.run_node(
			"other_site_sign_in.mjs",
			f"{utils.playwright_root()}/playwright/index.mjs",
			utils.site_host(),
			str(utils.webserver_port()),
			*(f"{email}={code}" for email, code in accounts),
		)
		self.assertEqual(run.returncode, 0, f"{run.stdout[-2000:]}\n{run.stderr[-3000:]}")
		seen = json.loads(run.stdout)
		for (email, _code), (browser, found) in zip(accounts, seen.items(), strict=True):
			with self.subTest(browser=browser):
				if found is None:
					self.skipTest(f"{browser} is not installed")
				self.assertEqual(len(found["attacks"]), 7)
				for attack, result in found["attacks"].items():
					self.assertEqual((attack, result["user"]), (attack, "Guest"))
					self.assertGreaterEqual(result["status"], 400, attack)
				self.assertEqual(found["script"], "Guest")
				self.assertEqual(found["login"], email, "and /login takes the same code")
