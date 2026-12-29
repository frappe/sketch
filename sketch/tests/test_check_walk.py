# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A check always answers with a report: the walk stops in time, and names what it left out.

`check_walk.mjs` drives `runCheck` against a stub Viewer and prints one JSON document, read once for the class. The
margins are wide, so a busy machine does not fail them: what they catch is a wait on every page.
"""

import json
import unittest
from unittest import TestCase

from sketch.tests import utils

SCRIPT = "check_walk.mjs"


class TestCheckWalk(TestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason()
		if reason:
			raise unittest.SkipTest(reason)

		run = utils.run_node(SCRIPT, utils.playwright_entry(utils.playwright_root()), timeout=180)
		if run.returncode:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-2000:]}\n{run.stderr[-2000:]}")
		cls.answers = json.loads(run.stdout)

	def assert_all_seen(self, name: str, looks: int, seconds: int):
		answer = self.answers[name]
		self.assertEqual(answer["status"], "ok")
		self.assertEqual((len(answer["visited"]), answer["screenshots"], answer["skipped"]), (looks, looks, []))
		self.assertLess(answer["ms"], seconds * 1000)

	def test_a_page_with_no_chart_waits_for_none(self):
		self.assert_all_seen("plain", 20, 8)

	def test_a_lazy_image_below_the_fold_is_not_waited_for(self):
		self.assert_all_seen("lazy", 12, 6)

	def test_twenty_pages_and_twelve_options_fit_in_one_check(self):
		self.assert_all_seen("options", 32, 12)

	def test_an_image_on_screen_is_waited_for_and_then_left(self):
		self.assert_all_seen("pending", 1, 6)
		self.assertGreaterEqual(self.answers["pending"]["ms"], 1500)

	def test_a_chart_that_comes_late_is_waited_for_until_it_has_grown(self):
		self.assert_all_seen("late", 1, 8)
		self.assertGreaterEqual(self.answers["late"]["ms"], 1500 + 1200)

	def test_every_page_comes_before_any_option(self):
		answer = self.answers["short"]
		pages = ["/", "/p1", "/p2", "/p3"]
		self.assertEqual(answer["visited"][: len(pages)], pages)
		self.assertLess(answer["ms"], 8500)

	def test_a_walk_that_runs_out_of_time_names_what_it_left_out(self):
		answer = self.answers["tight"]
		self.assertLess(answer["ms"], 6000)
		self.assertTrue(answer["visited"])
		left_out = [entry["route"] for entry in answer["skipped"]]
		every = ["/", *(f"/p{n}" for n in range(1, 6)), *(f"/?v=card.o{n}" for n in range(3))]
		self.assertEqual([*answer["visited"], *left_out], every)

	def test_a_page_that_never_answers_does_not_cost_the_report(self):
		answer = self.answers["stuck"]
		self.assertLess(answer["ms"], 5000)
		self.assertEqual(answer["visited"], ["/", "/p1"])
		self.assertEqual([entry["route"] for entry in answer["skipped"]], ["/p2", "/p3"])
		self.assertIn("with this route open", answer["skipped"][0]["reason"])

	def test_a_picture_that_never_comes_does_not_cost_the_report(self):
		for name in ("font", "cards"):
			with self.subTest(name):
				answer = self.answers[name]
				self.assertEqual((answer["status"], answer["visited"]), ("ok", ["/", "/p1"]))
				self.assertEqual([entry["route"] for entry in answer["skipped"]], ["/p2", "/p3"])
				self.assertLess(answer["ms"], 7000)

	def test_card_pictures_never_take_the_report_past_its_deadline(self):
		answer = self.answers["cut"]
		self.assertEqual((answer["status"], answer["visited"]), ("ok", ["/"]))
		self.assertLess(answer["ms"], 5000)
