# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""In Phone view, the status bar and the home bar dim with the page while a dialog or a sheet is open.

The Viewer draws both bars outside the page, so a dialog's backdrop stops at them. The page says which backdrops are over
its top and bottom edge (`tintsAt` in `runtime/agent/index.ts`), and each bar wears them. A bottom sheet runs into the home
bar, so its own backdrop does not dim that bar, and that of a dialog opened from it does.

`phone_bar_dims.mjs` drives the Viewer in a real browser. Skips when node, Playwright, the web server or the built shell
is absent. A skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "phone_bar_dims.mjs"

TREE = {
	"src/App.vue": "<template>\n  <RouterView />\n</template>\n",
	"src/pages/Home.vue": (
		"<script setup>\nimport { ref } from 'vue'\nimport { BottomSheet, Button, Dialog } from 'frappe-ui'\n"
		"const sheet = ref(false)\nconst dialog = ref(false)\n</script>\n\n"
		"<template>\n  <div class='flex gap-2 p-4'>\n"
		"    <Button label='Open sheet' @click='sheet = true' />\n"
		"    <Button label='Open dialog' @click='dialog = true' />\n"
		"    <BottomSheet v-model:open='sheet' title='Menu'><p>In the sheet</p><Button label='Rename' @click='dialog = true' /></BottomSheet>\n"
		"    <Dialog v-model:open='dialog' title='Rename'><p>In the dialog</p></Dialog>\n"
		"  </div>\n</template>\n"
	),
	"src/router.ts": "import Home from './pages/Home.vue'\n\nexport default [{ path: '/', component: Home }]\n",
}


class TestPhoneBarDims(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built, so there is no shell page"
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("phonebar", "d2tphonebar")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-phone-bar-dims", files=TREE)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		frappe.db.commit()

		sid, _ = open_session(cls.owner)
		cls.addClassCleanup(delete_session, sid)
		viewer = f"/u/{utils.username_of(cls.owner)}/{cls.doc.slug}"
		entry = f"{utils.playwright_root()}/playwright/index.mjs"
		run = utils.run_node(SCRIPT, entry, utils.site_host(), str(utils.webserver_port()), viewer, sid)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)

	def dims(self, moment: str) -> tuple[int, int]:
		"""How many backdrops the status bar and the home bar wear."""
		return len(self.answer[moment]["top"]), len(self.answer[moment]["bottom"])

	def test_no_tint_with_nothing_open(self):
		self.assertEqual(self.dims("closed"), (0, 0))
		self.assertEqual(self.dims("closedAgain"), (0, 0))

	def test_a_sheet_dims_the_status_bar_and_not_the_home_bar_it_runs_into(self):
		self.assertEqual(self.dims("sheet"), (1, 0))
		self.assertEqual(self.dims("sheetAgain"), (1, 0))

	def test_a_dialog_over_a_sheet_dims_the_sheet_and_the_home_bar_under_it(self):
		self.assertEqual(self.dims("dialogOverSheet"), (2, 1))

	def test_a_dialog_dims_both_bars_in_its_backdrops_colour(self):
		self.assertEqual(self.dims("dialog"), (1, 1))
		self.assertEqual(self.answer["dialog"]["top"], [self.answer["backdrop"]])
		self.assertEqual(self.answer["dialog"]["bottom"], [self.answer["backdrop"]])

	def test_no_errors(self):
		self.assertEqual(self.answer["errors"], [])
