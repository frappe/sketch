# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A page that means harm neither keeps the check service nor runs where its pictures are drawn.

A Prototype is JavaScript one user wrote, and `for (;;);` in it stops a page
from answering anything at all. The caller gets an answer when the time is up.
The run itself has to end as well, or each such page keeps a browser context
and a place in the queue until checkd is restarted.

A recording's stills are the page's own markup, drawn again on the site's
origin (`checkd/record-lib.mjs`). Markup can carry a script.

`checkd_hostile_page.mjs` starts a checkd of its own with room for one run. Skips
when node or Playwright is absent. A skip is not a pass.
"""

import base64
import io
import json
import socket
import unittest

from frappe.tests import IntegrationTestCase
from PIL import Image

from sketch.tests import utils

SCRIPT = "checkd_hostile_page.mjs"


class TestCheckdHostilePage(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if reason := utils.node_reason():
			raise unittest.SkipTest(reason)

		with socket.socket() as probe:
			probe.bind(("127.0.0.1", 0))
			port = probe.getsockname()[1]
		run = utils.run_node(SCRIPT, str(port))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answers = json.loads(run.stdout)

	def test_the_caller_is_told_that_the_time_is_up(self):
		self.assertIn("did not finish", self.answers["check"]["message"])
		self.assertIn("did not finish", self.answers["flows"]["message"])

	def test_the_next_run_has_its_place(self):
		self.assertEqual(self.answers["checkAfter"]["status"], "ok")
		self.assertEqual(self.answers["flowsAfter"]["status"], "ok")

	def test_a_recording_ends_with_the_caller_that_hung_up(self):
		# This page cannot be recorded, which only a recording that started can say. "busy" is a lane still taken.
		self.assertEqual(self.answers["recordAfter"]["status"], "boot-failed")

	def test_a_still_is_drawn_and_runs_nothing(self):
		self.assertEqual(sorted(self.answers["still"]["files"]), ["0-e", "0-s", "1-c"])
		self.assertEqual(self.answers["reached"], ["/picture"])

	def test_the_still_that_is_kept_has_nothing_in_it_that_acts_or_leads_anywhere(self):
		kept = self.answers["still"]["kept"]
		self.assertIn("<b>words</b>", kept)
		self.assertIn('href="#"', kept)
		self.assertIn('src="sketch-pic-0(%23b)"', kept)
		# HTML closes a <p> at a <div>, so there it is one that may hold it.
		self.assertIn('<div class="q"><i>in</i><div>block</div></div>', kept)
		for gone in ("script", "onerror", "picture", "ping", "action", "iframe"):
			self.assertNotIn(gone, kept)

	def test_styles_are_kept_without_an_address_that_asks_for_something(self):
		styled = self.answers["styled"]
		self.assertNotRegex(styled["kept"], "asked|outside")
		# What is in quotes already has its own written another way.
		self.assertEqual(styled["kept"].replace("&quot;", '"').count('url("data:,")'), 8, styled["kept"])
		for stays in (
			'url("/sketch-runtime/1.3.0/Inter.var.woff2?v=3.19")',
			"url(\"data:font/woff2;base64,AAAA\")",
			'content: "url(words)"',
			'url("#own")',
			'url("sketch-pic-0(%23b)")',
			'mask="url(#own)"',
		):
			self.assertIn(stays, styled["kept"])

	def test_a_text_that_is_another_page_once_it_is_read_is_not_kept(self):
		styled = self.answers["styled"]
		self.assertEqual((styled["copies"], sorted(styled["photos"])), (["styled"], ["string", "text"]))

	def test_a_still_that_is_far_larger_once_drawn_is_not_kept(self):
		self.assertEqual(self.answers["bomb"], [0, -1])
		self.assertEqual(self.answers["escaped"], [0, -1])

	def test_styles_far_larger_than_those_of_any_page_are_not_kept(self):
		self.assertEqual(self.answers["sheets"], [0, -1])

	def test_a_page_that_is_too_large_to_be_kept_has_a_large_picture(self):
		many, heavy = self.answers["many"], self.answers["heavy"]
		self.assertEqual((many["copies"], list(many["photos"])), (["few"], ["many"]))
		self.assertEqual((heavy["copies"], list(heavy["photos"])), ([], ["heavy"]))
		for answer in (many, heavy):
			for pair in answer["photos"].values():
				self.assertTrue({f"{number}-l" for number in pair} <= set(answer["files"]), answer["files"])
			self.assertFalse(answer["unfinished"])

	def test_a_page_does_not_speak_for_the_service(self):
		# Each of these has the caller ask again, for ever if the page may say it.
		for key in ("busy", "stopped", "busyList", "stoppedList"):
			self.assertEqual(self.answers[key]["status"], "boot-failed", key)

	def test_a_page_that_never_stops_handing_over_is_cut_off(self):
		# 20 MB each: the seventh is past what is kept of one recording.
		self.assertEqual(self.answers["endless"], {"status": "ok", "lots": 7})

	def test_a_part_with_a_size_no_part_has_is_cut_out_as_it_is(self):
		sizes = {}
		for name, picture in self.answers["crops"]["parts"].items():
			with Image.open(io.BytesIO(base64.b64decode(picture))) as opened:
				sizes[name] = opened.size
		# At two pixels to one, with the page around it.
		self.assertEqual(sizes, {"fine": (496, 296), "huge": (248, 248), "none": (248, 248)})
