# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Over an open page dialog, the Viewer's bar wears the backdrop's tint as one piece, and stays usable.

The bar ([Annotate | device | theme | Demo], `runtime/shell/DemoPill.vue`) is drawn by the shell, outside the frame.
The frame reports a modal dialog's backdrop colour (`runtime/agent/index.ts` backdrop), and the bar lays that tint over
itself. Annotate once sat above the tint, so its white keycap stayed bright on the scrim. Now the tint covers every
button, lifts while the bar is hovered or focused, and lets presses through: Annotate and Demo work and the dialog stays
open, so people can annotate it.

`bar_over_dialog.mjs` drives the owner's Viewer in a real browser. Skips when node, Playwright, the web server or the
built shell is absent. A skip is not a pass.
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

SCRIPT = "bar_over_dialog.mjs"

# A board whose card menu opens a frappe-ui Dialog, with a Demo state so the bar has a Demo button.
HOME = """<script setup>
import { ref } from 'vue'
import { Button, Dialog, Dropdown } from 'frappe-ui'
import { useDemoState } from 'sketch:variants'

useDemoState('Board', ['Todo', 'Done'])
const open = ref(false)
</script>

<template>
  <div class="min-h-screen bg-surface-base p-6 text-ink-gray-8">
    <h1 class="mb-4 text-xl font-semibold">Board</h1>
    <div class="flex w-64 items-center justify-between rounded-lg border p-3">
      <span>Plan launch</span>
      <Dropdown :options="[{ label: 'Change cover…', onClick: () => (open = true) }]">
        <Button variant="ghost" icon="lucide-more-horizontal" aria-label="More" />
      </Dropdown>
    </div>
    <Dialog v-model:open="open" title="Change cover" :actions="[{ label: 'Cancel', onClick: () => (open = false) }, { label: 'Apply', variant: 'solid', onClick: () => (open = false) }]">
      <div class="grid grid-cols-4 gap-2"><button v-for="n in 8" :key="n" class="h-20 rounded bg-surface-gray-2" /></div>
    </Dialog>
  </div>
</template>
"""

TREE = {
	"src/App.vue": "<template><RouterView /></template>\n",
	"src/pages/Home.vue": HOME,
	"src/router.ts": (
		"import type { RouteRecordRaw } from 'vue-router'\nimport Home from './pages/Home.vue'\n\n"
		"const routes: RouteRecordRaw[] = [{ path: '/', component: Home }]\n\nexport default routes\n"
	),
}


class TestBarOverDialog(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built, so there is no shell page"
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("bardlg", "d2tbardlg")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-bar-over-dialog", files=TREE)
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

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def test_no_tint_without_a_dialog(self):
		self.assertFalse(self.answer["closed"]["tint"], self.say())

	def test_the_frame_reports_the_dialogs_backdrop(self):
		# The modal detection: the bar's tint is the colour of the page's own backdrop.
		under = self.answer["desktop"]
		self.assertTrue(under["tint"], self.say())
		self.assertEqual(under["tintColour"], under["backdropColour"], self.say())

	def test_the_tint_covers_every_button_at_rest(self):
		under = self.answer["desktop"]
		self.assertEqual(under["restOpacity"], "1", self.say())
		self.assertEqual(under["buttonsOver"], [], self.say())

	def test_the_tint_lifts_while_hovered_or_focused(self):
		under = self.answer["desktop"]
		self.assertEqual(under["hoverOpacity"], "0", self.say())
		self.assertEqual(under["focusOpacity"], "0", self.say())

	def test_annotate_works_and_the_dialog_stays_open(self):
		under = self.answer["desktop"]
		self.assertEqual(under["annotatePressed"], "true", self.say())
		self.assertTrue(under["dialogOpenAfterAnnotate"], self.say())

	def test_demo_opens_and_the_dialog_stays_open(self):
		under = self.answer["desktop"]
		self.assertTrue(under["cardOpen"], self.say())
		self.assertTrue(under["dialogOpenAfterDemo"], self.say())

	def test_escape_closes_the_card_and_not_the_dialog(self):
		under = self.answer["desktop"]
		self.assertFalse(under["cardOpenAfterEscape"], self.say())
		self.assertTrue(under["dialogOpenAfterEscape"], self.say())

	def test_the_tint_goes_with_the_dialog(self):
		self.assertFalse(self.answer["desktop"]["tintAfterClose"], self.say())

	def test_on_a_phone_the_bar_is_tinted_and_clear_of_the_dialog(self):
		phone = self.answer["phone"]
		self.assertTrue(phone["tint"], self.say())
		self.assertFalse(phone["meetsDialog"], self.say())
		self.assertTrue(phone["dialogOpenAfterAnnotate"], self.say())

	def test_no_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
