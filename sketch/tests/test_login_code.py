# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""/login after a refused code, and where the other Sign in buttons lead, in a real browser.

`login_code.mjs` answers the sign-in calls itself, so no email goes out.

Skips when node, Playwright, the web server or the built frontend is absent. A
skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch.tests import utils

SCRIPT = "login_code.mjs"
REFUSAL = "That code didn't work"
EMPTY = [""] * 6


class TestLoginCode(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", "www", "sketch.html")):
			reason = "the frontend is not built, so there is no feed page"
		if reason:
			raise unittest.SkipTest(reason)

		entry = f"{utils.playwright_root()}/playwright/index.mjs"
		run = utils.run_node(SCRIPT, entry, utils.site_host(), str(utils.webserver_port()))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.seen = json.loads(run.stdout)

	def say(self) -> str:
		return json.dumps(self.seen, indent=1)[:4000]

	def test_a_refused_code_empties_the_boxes_and_starts_over(self):
		for step in ("refused", "refusedAgain"):
			with self.subTest(step=step):
				self.assertEqual(self.seen[step]["boxes"], EMPTY, self.say())
				self.assertEqual(self.seen[step]["focus"], 0, self.say())
				self.assertEqual(self.seen[step]["error"], REFUSAL, self.say())

	def test_a_screen_reader_hears_the_error_after_the_focus_moves(self):
		refused = self.seen["refused"]
		self.assertEqual(refused["role"], "alert", self.say())
		self.assertEqual((refused["description"], refused["invalid"]), (REFUSAL, "true"), self.say())

	def test_the_error_stays_until_the_first_digit(self):
		self.assertEqual(self.seen["notADigit"]["error"], REFUSAL, self.say())
		self.assertEqual(self.seen["firstDigit"]["error"], "", self.say())
		self.assertIsNone(self.seen["firstDigit"]["invalid"], self.say())

	def test_only_the_sixth_digit_sends(self):
		self.assertEqual(self.seen["sentBeforeTheSixth"], 1, self.say())
		self.assertEqual(self.seen["sent"], ["000000", "123456"], self.say())

	def test_both_feed_buttons_remember_no_page_and_count_as_themselves(self):
		"""Nothing remembered means My prototypes, where a new person finds the setup steps."""
		self.assertEqual(self.seen["feed"]["hero"], {"places": ["feed_hero"], "kept": None}, self.say())
		self.assertEqual(self.seen["feed"]["bar"], {"places": ["top_bar"], "kept": None}, self.say())

	def test_a_page_that_does_not_open_comes_back_to_the_page_inside_it(self):
		self.assertEqual(
			self.seen["closed"], "/u/nobody-here/nothing?theme=dark#/deals?s=deals.loading", self.say()
		)

	def test_resend_stays_locked_for_as_long_as_the_server_says(self):
		self.assertRegex(self.seen["locked"].strip(), "^Resend in [67]s$", self.say())

	def test_no_page_errors(self):
		self.assertEqual(self.seen["errors"], [], self.say())
