# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The pages of a recording, drawn again in the browser of whoever reads the canvas.

They are a stranger's markup, on a page that acts as the reader. `map_copies.mjs` packs a page that tries everything
markup can, with nothing taken out of it, and opens the canvas on it: a frame without scripts and its CSP are all that
holds it (`runtime/map/copies.ts`). What checkd takes out before that is in `test_checkd_hostile_page.py`.

It runs in Chromium, and in WebKit and Firefox when Playwright has them. Skips when node, Playwright, the web server or
the built frontend is absent. A skip is not a pass.
"""

import json
import os
import socket
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import maps, prototype_theme
from sketch.tests import utils
from sketch.tests.test_maps import PICTURE, screen, step
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import MAP_HTML

SCRIPT = "map_copies.mjs"
#: The last two only where they are installed. `npx playwright install webkit firefox` in checkd brings them.
ENGINES = ("chromium", "webkit", "firefox")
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
		"files": {"0-s": PICTURE, "1-c": bundle, "2-l": PICTURE},
		"map": {
			"v": 1,
			"size": {"w": 1280, "h": 800},
			"home": "home",
			"screens": [screen("home"), screen("two", parent="home"), screen("big", parent="home")],
			"areas": [{"name": "All", "ids": ["home", "two", "big"]}],
			"links": [],
			"flows": [flow],
			"pics": {key: [0, 0] for key in (*keys, "big")},
			"copies": {key: [1, 0 if key == "home" else 1] for key in keys},
			"photos": {"big": [2, 2]},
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
		cls.pin = doc.pin
		with socket.socket() as probe:
			probe.bind(("127.0.0.1", 0))
			outside = probe.getsockname()[1]
		about = {
			"outside": outside,
			"playwright": utils.playwright_entry(utils.playwright_root()),
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"viewer": cls.viewer,
			"pin": cls.pin,
		}
		maps.store(doc.name, recorded(node("pack", about)["packed"]), maps.revision(doc.name))
		frappe.db.commit()
		answers = {}
		for engine in ENGINES:
			# One each, as the theme they choose is kept for them, even after they are gone.
			reader = utils.make_user(f"mapreader-{engine}", f"d2tmapreader-{engine}")
			cls.addClassCleanup(utils.drop_user, reader)
			prototype_theme.write(reader, "light")
			sid, _token = open_session(reader)
			cls.addClassCleanup(delete_session, sid)
			answers[engine] = node("read", {**about, "engine": engine, "sid": sid}) | {"reader": reader}
		cls.answers = {engine: answer for engine, answer in answers.items() if not answer.get("absent")}

	def each(self) -> list[tuple[dict, str]]:
		"""What every browser that is installed answered, and the same to read when it is wrong."""
		return [
			(answer, f"{engine}: {json.dumps(answer, indent=1)[:6000]}")
			for engine, answer in self.answers.items()
		]

	def test_the_pages_are_drawn_over_the_tiles_and_enlarged(self):
		for answer, said in self.each():
			self.assertEqual(set(answer["bundles"]), {200}, said)
			self.assertEqual([copy["shown"] for copy in answer["tiles"]], [True, True], said)
			self.assertEqual([copy["shown"] for copy in answer["enlarged"]], [True], said)
			self.assertEqual(answer["errors"], [], said)

	def test_a_page_that_could_not_be_kept_is_its_large_picture(self):
		for answer, said in self.each():
			self.assertEqual(answer["large"], [["0-s.webp", "2-l.webp"]] * 2, said)

	def test_a_page_gets_the_runtimes_own_font_and_the_canvas_asks_for_it_as_nobody(self):
		"""Once for all of its pages: the canvas is opened four times."""
		for answer, said in self.each():
			self.assertEqual(
				{tuple(font) for font in answer["fonts"]},
				{(f"/sketch-runtime/{self.pin}/Inter.var.woff2", False)},
				said,
			)
			self.assertLessEqual(len(answer["fonts"]), 4, said)
			self.assertEqual(answer["fonted"], ["z"], said)

	def test_the_reader_is_still_who_they_were(self):
		"""A request of the page to Sketch is one of the reader, and Frappe takes a session from its address."""
		for answer, said in self.each():
			self.assertGreater(answer["seen"], 10, said)
			self.assertEqual(answer["who"], [answer["reader"]] * 2, said)

	def test_no_script_may_run_in_one(self):
		"""The canvas reaches into the frame, to scroll its page. That is safe only while no script runs in there."""
		for answer, said in self.each():
			for copy in answer["tiles"] + answer["enlarged"]:
				self.assertEqual(copy["sandbox"], "allow-same-origin", said)

	def test_a_hostile_page_runs_nothing_asks_for_nothing_and_leads_nowhere(self):
		for answer, said in self.each():
			self.assertEqual(answer["reached"], [], said)
			for after in (answer["afterTiles"], answer["afterEnlarged"]):
				self.assertGreaterEqual(after["tried"], 12, said)
				# `inside`: none of it is in the document of the canvas.
				self.assertEqual((after["ran"], after["inside"]), (None, 0), said)
				self.assertTrue(after["url"].startswith(f"{self.viewer}?map=1"), said)

	def test_a_hostile_page_takes_no_click_no_key_and_no_focus(self):
		for answer, said in self.each():
			hands = answer["afterTiles"]["hands"]
			self.assertEqual(answer["focus"], "body", said)
			self.assertNotIn("iframe", hands["focus"], said)
			self.assertEqual(hands["clicks"], 1, said)
			self.assertGreaterEqual(hands["keys"], len(hands["focus"]), said)

	def test_its_styles_stay_in_its_frame(self):
		for answer, said in self.each():
			for after in (answer["afterTiles"], answer["afterEnlarged"]):
				self.assertEqual(after["styled"], 0, said)
				self.assertGreater(after["styledInFrames"], 20, said)

	def test_the_glow_stays_on_its_control_while_the_page_scrolls(self):
		for answer, said in self.each():
			before, after = answer["glow"]
			self.assertLess(after["top"], before["top"] - 50, said)
			for at in (before, after):
				for gap in at["off"]:
					self.assertAlmostEqual(gap, 3, delta=0.6, msg=said)

	def test_what_the_page_inherits_is_as_on_its_picture(self):
		"""`body { line-height: inherit }` is Tailwind's, and what it inherits is said of the host of a shadow root."""
		for answer, said in self.each():
			self.assertEqual(answer["line"], "40px", said)

	def test_dark_is_the_page_as_it_was_in_dark(self):
		for answer, said in self.each():
			self.assertEqual(answer["words"], ["Rows", "Dark rows"], said)
