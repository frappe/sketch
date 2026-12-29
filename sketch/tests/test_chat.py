# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The `Chat` part of `sketch:ui`, used in a browser (`chat_frame.mjs`).

Its pieces wait on each other: the thinking, then the words, then Send again. What went wrong while it was built is
what is asserted here: a stopped reply still printed its answer, and a new chat started in the middle of a reply left
the composer on Stop for good.

Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch.tests import utils

PAGE = """<script setup>
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { Chat, Page } from 'sketch:ui'
const messages = ref([])
const answer = (question, { quotes }) => ({
  steps: [{ label: 'Reading the invoices' }], text: `${quotes.length ? `About ${quotes.length} parts: ` : ''}**Two** invoices are late [1].\\n\\n- Chase Tidewell first.`,
  sources: [{ name: 'Invoices', title: 'INV-7', to: '/' }],
})
</script>

<template>
  <Page title="Assistant" fill>
    <template #actions><Button label="New chat" @click="messages = []" /></template>
    <Chat v-model:messages="messages" title="Good morning" :answer="answer" :suggestions="[{ label: 'Who is late?' }]" />
  </Page>
</template>
"""
SMALL = """<script setup>
import { Composer } from 'sketch:ui'
</script>

<template><div id="small"><Composer compact :models="[{ label: 'Auto' }]" /></div></template>
"""
TREE = {
	"src/App.vue": "<template><RouterView /></template>",
	"src/pages/Home.vue": PAGE,
	"src/pages/Small.vue": SMALL,
	"src/router.ts": """import Home from './pages/Home.vue'
import Small from './pages/Small.vue'

export default [{ path: '/', component: Home }, { path: '/small', component: Small }]
""",
}


class TestChat(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("chat", "d2tchat")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-chat", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		frappe.db.commit()

		run = utils.run_node(
			"chat_frame.mjs",
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			f"/u/{utils.username_of(cls.owner)}/d2t-chat?frame=1",
			timeout=120,
		)
		if run.returncode:
			raise AssertionError(f"chat_frame.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)
		cls.seen = cls.answer["seen"]

	def test_it_boots_clean(self):
		self.assertEqual(self.answer["status"], "ok", self.answer)
		self.assertEqual(self.answer["errors"], [])

	def test_it_opens_on_a_greeting_and_suggestions(self):
		self.assertIn("Good morning", self.seen["empty"])
		self.assertIn("Who is late?", self.seen["empty"])

	def test_it_thinks_before_it_answers(self):
		self.assertIn("Thinking", self.seen["thinking"])
		self.assertNotIn("Good morning", self.seen["thinking"])
		self.assertNotIn("Chase Tidewell", self.seen["thinking"])

	def test_stop_while_thinking_leaves_no_answer(self):
		self.assertIn("Stopped after", self.seen["stopped"])
		self.assertNotIn("Chase Tidewell", self.seen["stopped"])

	def test_an_answer_arrives_whole_and_links_its_source(self):
		self.assertIn("Two invoices are late Invoices .", self.seen["answered"])
		self.assertIn("Chase Tidewell first.", self.seen["answered"])
		self.assertEqual(self.answer["links"], ["#/"])

	def test_selected_words_can_be_replied_to(self):
		self.assertEqual(self.answer["typing"], "TEXTAREA")
		self.assertEqual(self.answer["quotes"], ["Two invoices are late.", "Chase Tidewell first."])
		self.assertIn("About 2 parts: Two invoices", self.seen["replied"])

	def test_the_compact_composer_is_one_line_until_the_text_needs_more(self):
		empty, short, long, again = self.answer["heights"]
		self.assertLess(empty, 50)
		self.assertEqual([short, again], [empty, empty])
		self.assertGreater(long, 90)

	def test_a_new_chat_can_start_in_the_middle_of_a_reply(self):
		self.assertIn("Good morning", self.seen["new"])

	def test_nothing_moves_for_people_who_asked_for_less_motion(self):
		self.assertEqual(self.answer["moving"], 0)
