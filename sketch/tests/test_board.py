# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The `Board` part of `sketch:ui`, used in a browser (`board_frame.mjs`).

It stands on a copy of frappe-ui's Kanban, whose cards are not links: a link cannot be dragged. So what is asserted is
what that copy joins up: a card moves by mouse and by keyboard, the app hears of it, and a click still opens its page.

Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch.tests import utils

PAGE = """<script setup>
import { ref } from 'vue'
import { Board, BoardCard, Page } from 'sketch:ui'
const deals = ref([
  { id: 1, name: 'Kite Studio', stage: 'New', owner: 'Asha Rao', due: 'Jan 4' },
  { id: 2, name: 'Oakfield', stage: 'New', owner: 'Mei Lin', due: 'Jan 9' },
  { id: 3, name: 'Tidewell', stage: 'Won', owner: 'Asha Rao', due: 'Dec 20' },
])
const stages = [{ value: 'New', label: 'New' }, { value: 'Won', label: 'Won' }]
const add = (stage) => deals.value.push({ id: 4, name: 'Fernwood', stage, owner: 'Mei Lin', due: 'Jan 12' })
</script>

<template>
  <Page title="Deals" fill>
    <Board :items="deals" :stages="stages" :stage-of="(d) => d.stage" @move="(d, stage) => (d.stage = stage)" @add="add">
      <template #default="{ item }"><BoardCard :title="item.name" :company="item.name" fact="$4,200" :to="`/deals/${item.id}`" :facts="[{ icon: 'lucide-calendar', label: item.due }, { icon: 'lucide-user', label: item.owner, person: true }]" /></template>
    </Board>
  </Page>
</template>
"""
TREE = {
	"src/App.vue": "<template><RouterView /></template>",
	"src/pages/Deals.vue": PAGE,
	"src/pages/Deal.vue": "<template><p>Deal {{ $route.params.id }}</p></template>",
	"src/router.ts": """import Deals from './pages/Deals.vue'
import Deal from './pages/Deal.vue'

export default [{ path: '/', component: Deals }, { path: '/deals/:id', component: Deal }]
""",
}


class TestBoard(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("board", "d2tboard")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-board", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		frappe.db.commit()

		run = utils.run_node(
			"board_frame.mjs",
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			f"/u/{utils.username_of(cls.owner)}/d2t-board?frame=1",
			*filter(None, [os.environ.get("SKETCH_BOARD_PICTURES")]),
			timeout=120,
		)
		if run.returncode:
			raise AssertionError(f"board_frame.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)
		cls.columns = cls.answer["columns"]

	def test_it_boots_clean(self):
		self.assertEqual(self.answer["status"], "ok", self.answer)
		self.assertEqual(self.answer["errors"], [])

	def test_two_columns_stay_the_width_of_a_card(self):
		self.assertEqual(self.columns["start"], [["Kite Studio", "Oakfield"], ["Tidewell"]])
		self.assertTrue(280 <= self.answer["width"] <= 320, self.answer["width"])

	def test_a_card_moves_by_mouse_and_stays_where_it_was_put(self):
		self.assertEqual(self.columns["dragged"], [["Oakfield"], ["Kite Studio", "Tidewell"]])

	def test_a_card_moves_by_keyboard(self):
		self.assertEqual(sorted(self.columns["keyed"][0]), ["Kite Studio", "Oakfield"])
		self.assertEqual(self.columns["keyed"][1], ["Tidewell"])
		self.assertTrue(self.answer["stayed"], "moving a card opened it")

	def test_a_new_card_lands_in_its_stage(self):
		self.assertIn("Fernwood", self.columns["added"][0])

	def test_a_click_opens_the_cards_page(self):
		self.assertEqual(self.answer["opened"], "/deals/2")
