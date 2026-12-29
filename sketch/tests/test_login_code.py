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

from sketch import github_link
from sketch.tests import utils

SCRIPT = "login_code.mjs"
REFUSAL = "That code didn't work"
EMPTY = [""] * 6
ADDRESS = "waits@example.com"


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
		args = [entry, utils.site_host(), str(utils.webserver_port()), github_link.COOKIE]
		for _browser in range(2):
			args.append(frappe.generate_hash(length=32))
			github_link._write(args[-1], {"email": ADDRESS})
		if os.environ.get("SKETCH_SHOTS"):
			args.append(os.environ["SKETCH_SHOTS"])
		run = utils.run_node(SCRIPT, *args)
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

	def test_back_from_github_the_code_step_opens_by_itself_in_its_own_words(self):
		seen = self.seen["github"]
		self.assertEqual(seen["title"], "Check your email", self.say())
		self.assertEqual(seen["sub"], f"We sent a 6-digit code to {ADDRESS}.", self.say())
		self.assertEqual(seen["sent"], [{"email": ADDRESS}] * 3, "by itself, Resend, and typed again")

	def test_only_the_step_github_opened_may_link(self):
		"""Resend is the same step. The address sent from the form again is not, whoever sends it."""
		self.assertEqual(
			self.seen["github"]["entered"],
			[{"email": ADDRESS, "code": "000000", "github": github} for github in (True, True, False)],
			self.say(),
		)

	def test_change_email_has_the_address_and_a_reload_starts_over(self):
		seen = self.seen["github"]
		self.assertEqual((seen["filled"], seen["afterReload"]), (ADDRESS, ""), self.say())

	def test_a_code_that_was_not_sent_says_why_under_the_filled_field(self):
		self.assertEqual(self.seen["githubNotSent"], {"filled": ADDRESS, "codeStep": False}, self.say())

	def test_no_page_errors(self):
		self.assertEqual(self.seen["errors"], [], self.say())
