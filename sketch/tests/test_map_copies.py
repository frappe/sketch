# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The pages of a recording, drawn again in the browser of whoever reads the canvas.

They are a stranger's markup, on a page that acts as the reader. `map_copies.mjs` packs a page that tries everything
markup can, with nothing taken out of it, and opens the canvas on it: a frame without scripts and its CSP are all that
holds it (`runtime/map/copies.ts`). What checkd takes out before that is in `test_checkd_hostile_page.py`.

Skips when node, Playwright, the web server or the built frontend is absent. A skip is not a pass.
"""

import json
import os
import socket
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch import maps
from sketch.tests import utils
from sketch.tests.test_maps import PICTURE, screen, step
from sketch.viewer import MAP_HTML

SCRIPT = "map_copies.mjs"
TREE = {"src/App.vue": "<template><h1>hello</h1></template>\n"}


def node(doing: str, about: dict) -> dict:
	run = utils.run_node(SCRIPT, doing, json.dumps(about))
	if run.returncode != 0:
		raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
	return json.loads(run.stdout)


def recorded(bundle: str) -> dict:
	flow = {
		"id": "go",
		"name": "Go",
		"source": "found",
		"main": 2,
		"steps": [
			step("One", "two"),
			step("Two", "two") | {"at": {"x": 500, "y": 300, "w": 120, "h": 32, "r": 8}},
		],
		"forks": [],
	}
	keys = ("home", "two", "flow:go:0", "flow:go:1")
	return {
		"files": {"0-s": PICTURE, "1-c": bundle},
		"map": {
			"v": 1,
			"size": {"w": 1280, "h": 800},
			"home": "home",
			"screens": [screen("home"), screen("two", parent="home")],
			"areas": [{"name": "All", "ids": ["home", "two"]}],
			"links": [],
			"flows": [flow],
			"pics": {key: [0, 0] for key in keys},
			"copies": {key: [1, 0 if key == "home" else 1] for key in keys},
		},
	}


class TestMapCopies(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *MAP_HTML)):
			reason = "the frontend is not built, so there is no canvas page"
		if reason:
			raise unittest.SkipTest(reason)

		user = utils.make_user("mapcopies", "d2tmapcopies")
		cls.addClassCleanup(utils.drop_user, user)
		doc = utils.make_prototype(user, "d2t-copies", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		cls.viewer = "/u/d2tmapcopies/d2t-copies"
		with socket.socket() as probe:
			probe.bind(("127.0.0.1", 0))
			outside = probe.getsockname()[1]
		about = {
			"outside": outside,
			"playwright": utils.playwright_entry(utils.playwright_root()),
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"viewer": cls.viewer,
		}
		maps.store(doc.name, recorded(node("pack", about)["packed"]), maps.revision(doc.name))
		frappe.db.commit()
		cls.answer = node("read", about)

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def test_the_pages_are_drawn_over_the_tiles_and_enlarged(self):
		self.assertEqual(set(self.answer["bundles"]), {200}, self.say())
		self.assertEqual([copy["shown"] for copy in self.answer["tiles"]], [True, True], self.say())
		self.assertEqual([copy["shown"] for copy in self.answer["enlarged"]], [True], self.say())
		self.assertEqual(self.answer["errors"], [], self.say())

	def test_only_the_fonts_of_sketch_are_asked_for(self):
		ours = f"http://{utils.site_host()}:{utils.webserver_port()}/sketch-runtime/ours.woff2"
		self.assertEqual(set(self.answer["fonts"]), {ours}, self.say())

	def test_no_script_may_run_in_one(self):
		"""On a tile nothing can reach in either. Enlarged, the canvas can, to scroll it."""
		self.assertEqual({copy["sandbox"] for copy in self.answer["tiles"]}, {""}, self.say())
		self.assertTrue(all(copy["closed"] for copy in self.answer["tiles"]), self.say())
		self.assertEqual(
			{copy["sandbox"] for copy in self.answer["enlarged"]}, {"allow-same-origin"}, self.say()
		)

	def test_a_hostile_page_runs_nothing_asks_for_nothing_and_leads_nowhere(self):
		self.assertEqual(self.answer["reached"], [], self.say())
		for after in ("afterTiles", "afterEnlarged"):
			with self.subTest(after):
				# `inside`: none of it is in the document of the canvas.
				self.assertEqual(
					(self.answer[after]["ran"], self.answer[after]["inside"]), (None, 0), self.say()
				)
				self.assertTrue(self.answer[after]["url"].startswith(f"{self.viewer}?map=1"), self.say())

	def test_the_glow_stays_on_its_control_while_the_page_scrolls(self):
		before, after = self.answer["glow"]
		self.assertLess(after["top"], before["top"] - 50, self.say())
		for at in (before, after):
			for gap in at["off"]:
				self.assertAlmostEqual(gap, 3, delta=0.6, msg=self.say())

	def test_what_the_page_inherits_is_as_on_its_picture(self):
		"""`body { line-height: inherit }` is Tailwind's, and what it inherits is said of the host of a shadow root."""
		self.assertEqual(self.answer["line"], "40px", self.say())

	def test_dark_is_the_page_as_it_was_in_dark(self):
		self.assertEqual(self.answer["words"], ["Rows", "Dark rows"], self.say())
