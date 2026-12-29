# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The `Toolbar` part's filters, and the look of an open picker, used in a browser (`filters_frame.mjs`).

frappe-ui gives an open Button, Select and Combobox three different looks, and `sketch:ui` makes them one. A filter is
a Select, a Combobox when its list is long, or a MultiSelect when it takes several values.

Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch.tests import utils

PAGE = """<script setup>
import { ref } from 'vue'
import { Button, Combobox, Dropdown, MultiSelect, Select } from 'frappe-ui'
import { Page, Toolbar } from 'sketch:ui'
const options = ['One', 'Two']
const picked = ref({})
const filters = [
  { key: 'owner', label: 'Owner', icon: 'lucide-user', options: ['Asha Rao', 'Mei Lin'] },
  { key: 'role', label: 'Role', options: Array.from({ length: 12 }, (_, i) => `Role ${i + 1}`) },
  { key: 'skills', label: 'Skills', options: ['Vue', 'SQL'], multiple: true },
]
</script>

<template>
  <Page title="Candidates">
    <div data-test="triggers" class="flex gap-2">
      <Dropdown :options="[{ label: 'One' }]"><Button variant="outline" label="Button" /></Dropdown>
      <Select variant="outline" :options="options" placeholder="Select" side="bottom" />
      <Combobox variant="outline" trigger="button" :options="options" placeholder="Combobox" />
      <MultiSelect variant="outline" :options="options" placeholder="MultiSelect" />
    </div>
    <div data-test="bar"><Toolbar v-model:picked="picked" :filters="filters">3 waiting <b>too long</b><template v-if="true"><Button label="Newest first" /></template></Toolbar></div>
    <pre data-test="picked">{{ JSON.stringify(picked) }}</pre>
  </Page>
</template>
"""
TREE = {
	"src/App.vue": "<template><RouterView /></template>",
	"src/pages/Home.vue": PAGE,
	"src/router.ts": "import Home from './pages/Home.vue'\n\nexport default [{ path: '/', component: Home }]\n",
}


class TestFilters(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("filters", "d2tfilters")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-filters", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		frappe.db.commit()

		run = utils.run_node(
			"filters_frame.mjs",
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			f"/u/{utils.username_of(cls.owner)}/d2t-filters?frame=1",
			timeout=120,
		)
		if run.returncode:
			raise AssertionError(f"filters_frame.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)
		cls.picked = cls.answer["picked"]

	def test_it_boots_clean(self):
		self.assertEqual(self.answer["status"], "ok", self.answer)
		self.assertEqual(self.answer["errors"], [])

	def test_an_open_picker_looks_like_an_open_button(self):
		button = self.answer["open"]["Button"]
		for name in ("Select", "Combobox", "MultiSelect"):
			self.assertEqual(self.answer["open"][name], button, name)

	def test_a_short_list_picks_one_and_shows_the_face(self):
		self.assertEqual(self.picked["one"], {"owner": "Mei Lin"})
		self.assertEqual(self.answer["face"], 1)

	def test_a_long_list_can_be_searched(self):
		self.assertEqual(self.answer["search"], 1)
		self.assertEqual(self.picked["long"]["role"], "Role 9")

	def test_several_values_are_an_array(self):
		self.assertEqual(self.picked["several"]["skills"], ["Vue"])
		self.assertEqual(self.picked["two"]["skills"], ["Vue", "SQL"])

	def test_the_right_edge_keeps_controls_and_drops_words(self):
		self.assertEqual(self.answer["edge"], "Newest first")

	def test_any_takes_the_filter_off(self):
		self.assertNotIn("owner", self.picked["any"])
