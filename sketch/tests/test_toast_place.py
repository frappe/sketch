# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Where the Viewer's toasts stand (runtime/shell/toasts.ts, runtime/map/Map.vue), in a real browser.

A toast is 12px above the topmost thing Sketch has in the bottom right corner and flush with its right edge: the pill,
the annotate bar where that is above the pill, the view controls on the Canvas. While a sheet is up on a phone they are at the top instead (runtime/shared/toastPlace.ts).
Copying a link twice says so once.

`toast_place.mjs` opens the pages below and reports what it saw. Screenshots go to `SKETCH_SHOTS` when it is set.
Skips when node, Playwright, the web server or the built frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch.tests import test_canvas as canvas
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "toast_place.mjs"
TREE = {
	"src/App.vue": """<script setup>
import { toast } from 'frappe-ui'
import { Variants } from 'sketch:variants'
window.sayHi = () => toast.success('From the page')
</script>

<template>
  <main class="p-8">
    <h1 class="text-2xl">Night buses</h1>
    <Variants name="Cards">
      <template #plain><p class="p-6">Plain card</p></template>
      <template #busy><p class="p-6">Busy card</p></template>
    </Variants>
  </main>
</template>
""",
	"src/router.ts": "export default []\n",
}
GAP = 12


class TestToastPlace(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		owner = utils.make_user("toastowner", "d2ttoastowner")
		cls.addClassCleanup(utils.drop_user, owner)
		page = utils.make_prototype(owner, "d2t-toast-page", files=TREE)
		cls.addClassCleanup(utils.drop_prototype, page.name)
		frappe.db.set_value("Sketch Prototype", page.name, "is_page", 1)
		design = utils.make_prototype(owner, "d2t-toast-design", files=TREE)
		cls.addClassCleanup(utils.drop_prototype, design.name)
		drawn = utils.make_prototype(owner, "d2t-toast-canvas", files=canvas.TREE)
		cls.addClassCleanup(utils.drop_prototype, drawn.name)
		canvas.record(drawn.name)
		frappe.db.commit()

		sid, _ = open_session(owner)
		cls.addClassCleanup(delete_session, sid)
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-toast-place-")
		os.makedirs(shots, exist_ok=True)

		run = utils.run_node(
			SCRIPT,
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			sid,
			f"/u/{utils.username_of(owner)}/{page.slug}",
			f"/u/{utils.username_of(owner)}/{design.slug}",
			f"/u/{utils.username_of(owner)}/{drawn.slug}?map=1&view=variants&pick={canvas.SETS[0]['id']}",
			shots,
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if os.environ.get("SKETCH_SHOTS"):
			with open(os.path.join(shots, "toast-place.json"), "w") as out:
				json.dump(cls.answer, out, indent=1)

	def assert_stands_on(self, case: str, thing: str):
		"""The toast of `case` is 12px above `thing`, right edges in line."""
		seen = self.answer[case]
		with self.subTest(case=case):
			self.assertAlmostEqual(seen[thing]["top"] - seen["toast"]["bottom"], GAP, delta=1, msg=seen)
			self.assertAlmostEqual(seen["toast"]["right"], seen["corner"]["right"], delta=1, msg=seen)

	def test_above_the_pill(self):
		for case in ("page1280", "page1280Closed", "page390NoSheet", "design1280"):
			self.assert_stands_on(case, "corner")

	def test_at_the_top_of_a_phone_while_a_sheet_is_up_and_until_it_goes(self):
		for case in ("page390", "page390Closed"):
			with self.subTest(case=case):
				self.assertEqual(self.answer[case]["toast"]["top"], GAP)

	def test_above_the_annotate_bar_where_that_is_on_top(self):
		for case in ("design390Bar", "design1280BarAbove"):
			self.assert_stands_on(case, "bar")

	def test_above_the_view_controls_on_the_canvas(self):
		self.assert_stands_on("canvas1280", "corner")

	def test_above_the_bar_of_the_selected_option_on_a_phones_canvas(self):
		seen = self.answer["canvas390"]
		self.assertAlmostEqual(seen["corner"]["top"] - seen["toast"]["bottom"], GAP, delta=1, msg=seen)

	def test_copying_a_link_twice_says_so_once(self):
		self.assertEqual((self.answer["copies1280"], self.answer["copies390"]), (1, 1))

	def test_two_toasts_are_a_gap_apart(self):
		self.assertEqual((self.answer["apart1280"], self.answer["apart390"]), (14, 14))

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [])
