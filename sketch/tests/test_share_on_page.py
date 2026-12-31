# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Share on the owner's own Page (runtime/shell/ShareButton.vue), in a real browser.

The owner of a Page has a Share button at its top right, and it opens the gallery's Share dialog over the page. Nobody
else sees it or loads its code, and a Prototype never has it. The dialog brings what the gallery gives it: its calls are
let in, its toasts can be clicked without closing it, the focus goes back to the button, and an ended session is said.
The address bar follows who can open the page.

`share_on_page.mjs` opens the pages below and reports what it saw. Screenshots go to `SKETCH_SHOTS` when it is set.
Skips when node, Playwright, the web server or the built frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user

from sketch import api
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "share_on_page.mjs"
TITLE = "Why the last night bus is late on every third Thursday, and what the drivers say about it"
TREE = {
	"src/App.vue": """<script setup>
import { ref } from 'vue'
import { PageLayout } from 'sketch:page'
const sections = ['The waits', 'What to do', 'Every single stop', 'The last one'].map((label, i) => ({ id: `s${i}`, label }))
const large = ref(null)
</script>

<template>
  <main class="p-8">
    <h1 class="mt-10 text-2xl">Night buses</h1>
    <button @click="large.showModal()">Open large</button>
    <dialog ref="large">A large picture</dialog>
    <PageLayout :sections="sections">
      <section v-for="s in sections" :id="s.id" :key="s.id">
        <p v-for="n in 15" :key="n" class="mt-5">{{ s.id === 's0' ? `Line ${n} of the page.` : s.label }}</p>
      </section>
    </PageLayout>
  </main>
</template>
""",
	"src/router.ts": "export default []\n",
}
GAP = 12


class TestShareOnPage(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		for role in ("owner", "editor", "reader"):
			user = utils.make_user(f"sop{role}", f"d2tsop{role}")
			cls.addClassCleanup(utils.drop_user, user)
			setattr(cls, role, user)

		cls.page = utils.make_prototype(cls.owner, "d2t-share-page", files=TREE, title=TITLE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.page.name)
		frappe.db.set_value("Sketch Prototype", cls.page.name, "is_page", 1)
		cls.design = utils.make_prototype(cls.owner, "d2t-share-design", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.design.name)
		with set_user(cls.owner):
			api.invite_editor(cls.page.slug, utils.username_of(cls.editor))
		frappe.db.commit()

		sids = []
		for user in (cls.owner, cls.editor, cls.reader):
			sid, _ = open_session(user)
			cls.addClassCleanup(delete_session, sid)
			sids.append(sid)
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-share-page-")
		os.makedirs(shots, exist_ok=True)

		home = f"/u/{utils.username_of(cls.owner)}"
		run = utils.run_node(
			SCRIPT,
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			*sids,
			f"{home}/{cls.page.slug}",
			f"{home}/{cls.design.slug}",
			shots,
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)

	def owned(self, key: str):
		"""What the owner's part of the script saw. Where it stopped is a failure of the tests that read it, not of the rest."""
		if self.answer.get("fatal"):
			self.fail(f"{SCRIPT} stopped:\n{json.dumps(self.answer, indent=1)[-3000:]}")
		return self.answer[key]

	def test_the_owner_of_a_page_has_share_at_its_top_right(self):
		for width in ("1280", "390"):
			with self.subTest(width=width):
				box = self.owned("boxes")[width]
				self.assertAlmostEqual(box["top"], GAP, delta=0.5)
				self.assertAlmostEqual(box["right"], GAP, delta=0.5)

	def test_a_phones_row_of_contents_ends_before_share(self):
		self.assertLess(self.owned("contents")["last"], self.owned("contents")["share"])
		self.assertEqual(self.answer["readerContentsMargin"], "0px")

	def test_who_can_open_it_has_its_help_under_the_title_and_the_select_at_the_right_edge(self):
		row = self.owned("accessRow")
		self.assertAlmostEqual(row["help"]["left"], row["title"]["left"], delta=0.5)
		self.assertGreaterEqual(row["help"]["top"], row["title"]["bottom"])
		self.assertLess(row["help"]["right"], row["select"]["left"] - 8, "the help line wraps before the select")
		self.assertAlmostEqual((row["title"]["top"] + row["help"]["bottom"]) / 2, row["select"]["middle"], delta=2)
		self.assertAlmostEqual(row["select"]["right"], row["invite"]["right"], delta=0.5)
		self.assertGreater(row["select"]["left"], row["title"]["right"] + 8)
		self.assertEqual(
			row["described"],
			"Anyone can view it, read the files and fork it. It's listed in public prototypes.",
		)
		self.assertEqual(row["typing"], "email", "the work email's field keeps the focus")

	def test_a_long_organisation_is_cut_off_in_the_select_and_whole_in_its_list(self):
		seen = self.owned("longDomain")
		self.assertLessEqual(seen["share"], 0.601)
		self.assertEqual((seen["cut"], seen["title"]), ("ellipsis", 1), "and the title is on one line")
		self.assertEqual(seen["list"], {"inside": True, "cut": 0})

	def test_nobody_else_has_it_or_loads_its_code(self):
		for who in ("editor", "reader", "guest", "ownPrototype"):
			with self.subTest(who=who):
				self.assertEqual(self.answer["others"][who], {"buttons": 0, "code": 0})

	def test_the_server_refuses_everyone_but_the_owner(self):
		for user in (self.editor, self.reader, "Guest"):
			with set_user(user):
				for call in (
					lambda: api.share_info(self.page.slug),
					lambda: api.set_access(self.page.slug, "public"),
					lambda: api.invite_editor(self.page.slug, utils.username_of(self.reader)),
					lambda: api.remove_editor(self.page.slug, utils.username_of(self.editor)),
				):
					with (
						self.subTest(user=user),
						self.assertRaises((frappe.DoesNotExistError, frappe.PermissionError)),
					):
						call()

	def test_the_page_alone_and_a_printed_page_have_no_share(self):
		self.assertEqual(self.answer["frameButtons"], 0)
		self.assertFalse(self.owned("shownInPrint"))

	def test_it_gives_way_to_a_large_picture(self):
		self.assertEqual(self.owned("largePicture"), {"open": False, "closed": True})

	def test_the_address_follows_who_can_open_the_page(self):
		seen = self.owned("address")
		self.assertTrue(seen["link"]["key"])
		self.assertEqual(seen["link"]["copied"], seen["link"]["key"])
		self.assertEqual(seen["invited"], "")
		self.assertTrue(seen["linkAgain"])
		self.assertEqual(seen["public"], "")

	def test_a_click_on_a_toast_keeps_the_dialog(self):
		self.assertEqual(self.owned("copyLinkToast"), {"copied": True, "dialogs": 1})
		self.assertEqual(self.owned("undoToast"), {"removed": 0, "back": 1, "dialogs": 1})

	def test_the_focus_goes_back_to_share(self):
		self.assertEqual(self.owned("focusAfter"), {"early": "Share", "escape": "Share"})

	def test_a_letter_in_the_dialog_is_no_tool_key(self):
		self.assertEqual(self.owned("annotateBar"), {"inDialog": False, "onPage": True})

	def test_a_failed_read_can_be_tried_again(self):
		self.assertEqual(self.owned("failedRead"), {"retry": 1, "people": 2})

	def test_an_ended_session_is_said_and_the_link_secret_is_not_kept(self):
		ended = self.owned("signedOut")
		self.assertEqual((ended["beforePress"], ended["said"]), (0, 1))
		self.assertEqual(ended["remembered"], f"/u/{utils.username_of(self.owner)}/{self.page.slug}")

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [])
