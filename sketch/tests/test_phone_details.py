# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The details of Sketch on a phone: what a check of every screen found, one test each, in a real browser with touch.

`phone_details.mjs` goes to each place in Chromium and in WebKit and says what it measured. Where the same thing must
hold, or must not change, on a desktop, it looks there too. The screens as a whole have `test_phone_screens.py`, the
dialogs `test_phone_dialogs.py`, and the browser's Back `test_sheet_back.py`.

Screenshots go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server, a Runtime or the built
frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user

from sketch import api, comments, versions, welcome
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "phone_details.mjs"
PAGE = """<script setup lang="ts">
import { Variants, useDemoState } from 'sketch:variants'
const state = useDemoState('State', ['Busy', 'Nobody has asked for leave this week'])
</script>

<template>
  <main class="min-h-screen p-4">
    <h1 class="text-xl">Leave</h1>
    <p>{{ state }}</p>
    <Variants name="Home layout">
      <template #grid><div>Grid</div></template>
      <template #list><div>List</div></template>
    </Variants>
  </main>
</template>
"""
PLAIN = '<template><main class="min-h-screen p-4"><h1 class="text-xl">Leave</h1></main></template>\n'
ROUTER = "export default []\n"
ANCHOR = {
	"route": "/",
	"selector": "h1",
	"offset": {"x": 0.5, "y": 0.5},
	"rect": {"x": 16, "y": 16, "w": 358, "h": 24},
}
THREADS = 14
SCREEN = 844
KEYBOARD = 300
THUMB = 44
FIELD = 40
UNREACHED = "Couldn't reach Sketch. Check your connection and try again."


class TestPhoneDetails(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)
		utils.require_runtime()

		cls.owner = utils.make_user("phonedet", "d2tphonedet")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		frappe.get_doc("User", cls.owner).add_roles("System Manager")
		reader = utils.make_user("phonedetrd", "d2tphonedetrd")
		cls.addClassCleanup(utils.drop_user, reader)
		cls.make_prototypes(reader)
		newcomer = utils.make_user("phonedetnew", "d2tphonedetnew")
		cls.addClassCleanup(utils.drop_user, newcomer)
		frappe.db.set_value("User", newcomer, welcome.FIELD, 1)
		frappe.db.commit()

		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-phone-details-")
		os.makedirs(shots, exist_ok=True)
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"shots": shots,
			"owner": cls.sign_in(cls.owner),
			"reader": cls.sign_in(reader),
			"newcomer": cls.sign_in(newcomer),
			"paths": {
				"comments": f"/u/d2tphonedet/{cls.tracker.slug}",
				"states": f"/u/d2tphonedet/{cls.states.slug}",
				"closed": f"/u/d2tphonedet/{cls.tracker.slug}",
			},
		}
		run = utils.run_node(
			SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup), timeout=900
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		frappe.db.rollback()

	@classmethod
	def sign_in(cls, user: str) -> str:
		sid, _ = open_session(user)
		cls.addClassCleanup(delete_session, sid)
		return sid

	@classmethod
	def prototype(cls, slug: str, title: str, page: str, **more):
		files = {"src/App.vue": page, "src/router.ts": ROUTER}
		doc = utils.make_prototype(cls.owner, slug, files=files, title=title, **more)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		return doc

	@classmethod
	def make_prototypes(cls, reader: str) -> None:
		cls.prototype("d2t-details-public", "Leave for all", PLAIN, is_public=True)
		cls.states = cls.prototype("d2t-details-states", "Leave states", PAGE)
		cls.tracker = cls.prototype("d2t-details-tracker", "Leave tracker", PLAIN)
		first = versions.record_created(cls.tracker, "Created from a prompt")
		manifest = json.loads(first.manifest)
		versions.record(cls.tracker, versions.REQUEST, "Say who is away", [], manifest)
		me = comments.commenter(cls.tracker.name, "d2tphonedet", cls.owner)
		for n in range(1, THREADS + 1):
			comments.add_thread(cls.tracker.name, me, ANCHOR, f"This is thread number {n}")
		done = comments.add_thread(cls.tracker.name, me, ANCHOR, "Already done")
		comments.set_resolved(cls.tracker.name, me, done, True)
		with set_user(cls.owner):
			api.invite_editor(cls.tracker.slug, utils.username_of(reader))

	def each(self, part: str) -> list:
		"""What each browser saw there."""
		self.assertIn("chromium", self.answer)
		seen = [self.answer[browser][part] for browser in ("chromium", "webkit") if browser in self.answer]
		self.assertFalse([one for one in seen if isinstance(one, str)])
		return seen

	def assert_thumb(self, area: list) -> None:
		self.assertGreaterEqual(min(area), THUMB, area)

	def test_a_shared_card_says_who_invited_on_a_phone_only(self):
		for seen in self.each("invited 390"):
			self.assertTrue(seen["line"])
			self.assert_thumb(seen["badge"])
		for seen in self.each("invited 1440"):
			self.assertFalse(seen["line"], "a desktop has it in the badge's tooltip")

	def test_a_dialog_from_a_menu_gives_the_focus_back(self):
		for width in (390, 1440):
			for seen in self.each(f"focus {width}"):
				self.assertEqual(set(seen.values()), {"Prototype actions"}, seen)
		for width, inside in ((390, "Back"), (1440, "Close")):
			for seen in self.each(f"focus inside {width}"):
				self.assertEqual(seen, [inside, "Version actions", "Comment options"])

	def test_files_and_history_offline_can_be_tried_again(self):
		for seen in self.each("offline"):
			self.assertEqual(seen, {"Files": [UNREACHED, True], "History": [UNREACHED, True]})

	def test_a_thumb_has_room(self):
		for part in ("public", "version"):
			for seen in self.each(part):
				self.assert_thumb(seen)
		for closes, undo in self.each("toast"):
			self.assert_thumb(closes)
			self.assert_thumb(undo)

	def test_settings_under_a_thumb(self):
		for seen in self.each("settings"):
			self.assertGreater(len(seen["rows"]), 3)
			self.assertTrue(all(seen["rows"]), "the bottom of a row opens that row")
			self.assertGreaterEqual(min(seen["copy"], seen["read"]), THUMB)

	def test_the_filter_of_reports_is_clear_of_its_tabs(self):
		for seen in self.each("reports"):
			self.assertEqual(seen, {"select": FIELD, "under": "radio"})

	def test_signing_in_is_as_tall_as_the_rest_on_a_phone_only(self):
		for height, width in ((FIELD, 390), (28, 1440)):
			for seen in self.each(f"sign in {width}"):
				self.assertEqual(seen, {"login": [height, height], "public": height, "closed": height})
		for seen in self.each("username"):
			self.assertEqual(seen, [FIELD] * 3)

	def test_the_comments_stand_on_the_keyboard_and_hold_still(self):
		for seen in self.each("comments"):
			self.assertEqual(seen["over"], SCREEN - KEYBOARD)
			self.assertEqual(seen["after"], SCREEN)
			self.assertEqual(
				(seen["held"], seen["rows"]), (True, 1), "one row left, and the field where it was"
			)

	def test_the_menu_of_the_comments_is_there_for_a_screen_reader(self):
		for seen in self.each("comments"):
			self.assertEqual(seen["menu"], 2)

	def test_the_menu_of_one_comment_has_room(self):
		for seen in self.each("comments"):
			self.assert_thumb(seen["actions"])

	def test_the_menus_of_the_demo_card_stay_off_the_edge(self):
		for seen in self.each("demo"):
			self.assertEqual(seen, [[True, True]] * 2)

	def test_the_hint_goes_when_the_tweaks_are_listed(self):
		for seen in self.each("tweaks"):
			self.assertEqual(seen, [1, 0])

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [])
