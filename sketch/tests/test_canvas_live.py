# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""An enlarged option of the Canvas becomes the prototype itself, and nobody sees it happen.

The copy that is there first and the page that takes its place are at the same place and in the same theme, whatever the
page sets for itself and however long it takes to grow (`runtime/map/Live.vue`). The recording is checkd's own, and
`canvas_live.mjs` enlarges its options in Chromium, and in WebKit when Playwright has it.

Skips when node, Playwright, the web server, checkd or the built frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase
from PIL import Image, ImageChops

from sketch import map_views, maps, prototype_theme
from sketch.tests import utils
from sketch.tests.test_maps import variants_of
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import MAP_HTML

SCRIPT = "canvas_live.mjs"
#: runtime/map/model.ts PART_EDGE
EDGE = 24
PART = "<div data-part style='width:300px;height:160px;background:#46a'><p>{}</p></div>"
ROWS = "<p v-for='n in {}' style='height:30px'>Row {{{{ n }}}}</p>"


def page(name: str, script: str = "", before: str = "", after: str = "") -> str:
	sets = variants_of(name, ("one", PART.format("One")), ("two", PART.format("Two")))
	return (
		"<script setup>\nimport { onMounted, ref } from 'vue'\nimport { Variants } from 'sketch:variants'\n"
		f"{script}\n</script>\n<template><div>{before}{sets}{after}</div></template>\n"
	)


#: What it does by itself it only does on the canvas, so the copy has none of it: it starts in the other theme and turns to
#: that again, and grows after it is ready.
FRAMED = "const framed = window.parent !== window\n"
TREE = {
	"src/App.vue": (
		"<script setup>\nimport { onMounted } from 'vue'\n"
		+ FRAMED
		+ "const root = document.documentElement\n"
		"const other = root.dataset.theme === 'dark' ? 'light' : 'dark'\n"
		"const turn = () => (root.dataset.theme = other)\n"
		"onMounted(() => framed && [0, 300, 700].forEach((ms) => setTimeout(turn, ms)))\n"
		"const flip = () => (root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark')\n</script>\n"
		"<template><div class='min-h-screen bg-surface-base text-ink-gray-9'>"
		"<button style='position:fixed;right:20px;top:20px' @click='flip'>Switch</button><RouterView /></div></template>\n"
	),
	"src/router.ts": (
		"import Home from './pages/Home.vue'\nimport Side from './pages/Side.vue'\nimport Quiet from './pages/Quiet.vue'\n"
		"export default [{ path: '/', component: Home }, { path: '/side', component: Side }, { path: '/quiet', component: Quiet }]\n"
	),
	"src/pages/Home.vue": page(
		"Far",
		FRAMED
		+ "const rows = ref(framed ? 3 : 60)\nonMounted(() => setTimeout(() => (rows.value = 60), 900))",
		ROWS.format("rows"),
		ROWS.format(20),
	),
	"src/pages/Side.vue": page(
		"Inside",
		"",
		"<div style='position:fixed;left:200px;top:60px;width:800px;height:600px;overflow:auto'>"
		+ ROWS.format(60),
		ROWS.format(20) + "</div>",
	),
	# It never hears what the canvas asks.
	"src/pages/Quiet.vue": page(
		"Mute", "window.addEventListener('message', (e) => e.stopImmediatePropagation(), true)"
	),
}


class TestCanvasLive(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason() or utils.checkd_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *MAP_HTML)):
			reason = "the frontend is not built, so there is no canvas page"
		if reason:
			raise unittest.SkipTest(reason)

		cls.user = utils.make_user("canvaslive", "d2tcanvaslive")
		cls.addClassCleanup(utils.drop_user, cls.user)
		prototype_theme.write(cls.user, "light")
		doc = utils.make_prototype(cls.user, "d2t-live", files=TREE)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		frappe.db.commit()
		with patch.object(map_views, "queue"):
			maps.record(doc.name)
		stamp = map_views.record(doc.name)
		with open(maps.file_path(doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			found = json.load(handle)
		sid, _token = open_session(cls.user)
		cls.addClassCleanup(delete_session, sid)
		frappe.db.commit()

		about = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"viewer": "/u/d2tcanvaslive/d2t-live",
			"sid": sid,
			"sets": {one["name"]: one["id"] for one in found["sets"]},
		}
		cls.answers = {}
		for engine in ("chromium", "webkit"):
			shots = tempfile.TemporaryDirectory()
			cls.addClassCleanup(shots.cleanup)
			run = utils.run_node(
				SCRIPT,
				utils.playwright_entry(utils.playwright_root()),
				json.dumps({**about, "engine": engine, "shots": shots.name}),
			)
			if run.returncode != 0:
				raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
			answer = json.loads(run.stdout)
			if not answer.get("absent"):
				cls.answers[engine] = {**answer, "shots": shots.name}

	def looks(self, *names: str):
		"""Each enlarged page of those, and the same to read when it is wrong."""
		for engine, answer in self.answers.items():
			for key, one in answer["looks"].items():
				if key.split()[0] in names:
					with self.subTest(engine=engine, look=key):
						yield key, one, json.dumps(one)

	def assertAt(self, one: dict, other: dict, said: str):
		for a, b in zip(one["at"], other["at"], strict=True):
			self.assertAlmostEqual(a, b, delta=1, msg=said)

	def test_the_page_is_where_the_copy_was(self):
		for key, one, said in self.looks("Far", "Inside"):
			self.assertTrue(one["live"], said)
			self.assertGreater(one["copy"]["at"][1], 0, said)
			self.assertLess(one["copy"]["at"][1], 800, said)
			if "scrolled" in key:
				self.assertLess(one["moved"], -100, said)
			self.assertAt(one["page"], one["copy"], said)
			self.assertAt(one["later"], one["copy"], said)

	def test_the_outline_goes_with_the_part_and_ends_where_that_scrolls(self):
		for key, one, said in self.looks("Far", "Inside"):
			first, last = one["outlined"]
			# It has an edge round it.
			across, down = one["copy"]["at"]
			self.assertAt(
				{"at": [n - EDGE for n in last["at"][2:]]}, {"at": [across + 300, down + 160]}, said
			)
			self.assertAlmostEqual(first["at"][0], max(first["within"][0], across - EDGE), delta=1, msg=said)
			self.assertAlmostEqual(last["at"][1] - first["at"][1], -one.get("moved", 0), delta=2, msg=said)
			# The box in the middle of the page, without its scroll bar, or the whole page.
			left, top, right, bottom = last["within"]
			if key.startswith("Inside"):
				self.assertEqual([round(n) for n in (left, top, bottom)], [200, 60, 660], said)
				self.assertTrue(980 < right <= 1000.5, said)
			else:
				self.assertEqual([round(n) for n in (left, top, bottom)], [0, 0, 800], said)

	def test_the_page_has_the_theme_of_the_canvas(self):
		for key, one, said in self.looks("Far", "Inside"):
			for when in ("copy", "page", "later"):
				self.assertEqual(one[when]["theme"], key.split()[1], said)

	def test_nothing_changes_on_the_screen(self):
		for engine, answer in self.answers.items():
			for name in ("Far", "Inside"):
				for theme in ("light", "dark"):
					with self.subTest(engine=engine, name=name, theme=theme):
						before, after = (
							Image.open(f"{answer['shots']}/{name}-{theme}-{when}.png").convert("RGB")
							for when in ("before", "after")
						)
						lit = ImageChops.difference(before, after).convert("L").histogram()
						self.assertLess(sum(lit[25:]) / sum(lit), 0.001)

	def test_its_own_switch_works_once_it_is_there_and_nothing_is_saved(self):
		for engine, answer in self.answers.items():
			with self.subTest(engine=engine):
				self.assertEqual(answer["looks"]["Far dark"]["switched"]["theme"], "light")
				self.assertEqual((answer["saved"], answer["errors"]), ([], []))
		self.assertEqual(prototype_theme.read(self.user), "light")

	def test_one_that_does_not_answer_stays_the_copy(self):
		for _key, one, said in self.looks("Mute"):
			self.assertEqual((one["live"], one["over"]), (False, "0"), said)
