# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""In Phone view, the status bar and the home bar dim with the page while a dialog or a sheet is open.

The Viewer draws both bars outside the page, so a dialog's backdrop stops at them. Each wears the backdrop's tint
(`runtime/shell/PhoneStage.vue`), except a bar the open panel runs into: a bottom sheet reaches the home bar, so that bar
keeps the sheet's colour.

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
NO_TINT = "rgba(0, 0, 0, 0)"

TREE = {
	"src/App.vue": "<template>\n  <RouterView />\n</template>\n",
	"src/pages/Home.vue": (
		"<script setup>\nimport { ref } from 'vue'\nimport { BottomSheet, Button, Dialog } from 'frappe-ui'\n"
		"const sheet = ref(false)\nconst dialog = ref(false)\n</script>\n\n"
		"<template>\n  <div class='flex gap-2 p-4'>\n"
		"    <Button label='Open sheet' @click='sheet = true' />\n"
		"    <Button label='Open dialog' @click='dialog = true' />\n"
		"    <BottomSheet v-model:open='sheet' title='Menu'><p class='p-4'>In the sheet</p></BottomSheet>\n"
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

	def test_no_tint_with_nothing_open(self):
		self.assertEqual(self.answer["closed"], {"top": NO_TINT, "bottom": NO_TINT})
		self.assertEqual(self.answer["closedAgain"], {"top": NO_TINT, "bottom": NO_TINT})

	def test_a_sheet_dims_the_status_bar_and_not_the_home_bar_it_runs_into(self):
		self.assertNotEqual(self.answer["sheet"]["top"], NO_TINT)
		self.assertEqual(self.answer["sheet"]["bottom"], NO_TINT)

	def test_a_dialog_dims_both_bars_alike(self):
		self.assertNotEqual(self.answer["dialog"]["top"], NO_TINT)
		self.assertEqual(self.answer["dialog"]["top"], self.answer["dialog"]["bottom"])

	def test_no_errors(self):
		self.assertEqual(self.answer["errors"], [])
