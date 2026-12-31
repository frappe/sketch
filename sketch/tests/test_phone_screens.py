# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sketch on a phone: the app's screens and the Viewer under a thumb, in a real browser with touch.

`phone_screens.mjs` opens the app's screens on two widths and measures what a thumb gets (`frontend/src/phone.css`), then
comments, writes a note and tweaks on a prototype, whose boxes stand at the bottom of the screen
(`runtime/shell/dock.ts`), and reads the "easier on a laptop" lines (`LaptopNote.vue`). The dialogs have a test of their
own (`test_phone_dialogs.py`).

Screenshots go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server, a Runtime or the built
frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "phone_screens.mjs"
ROUTER = "export default []\n"
LOW = """<template>
  <main class="flex min-h-screen flex-col p-4">
    <h1 class="text-xl">Leave</h1>
    <p class="mt-4">Three people are out this week.</p>
    <div class="mb-24 mt-auto rounded border p-4">Approve leave</div>
  </main>
</template>
"""
WIDE = """<template>
  <main class="w-[1200px] p-4"><h1 class="text-xl">Leave, on a big screen</h1></main>
</template>
"""
FRAMED = '<template><main data-slot="desktop-shell" class="p-4">Leave</main></template>\n'
HIDDEN = '<template><main class="p-4">Leave<div data-slot="desktop-shell" class="hidden">Leave</div></main></template>\n'
WELL = {"sideways": False, "short": [], "taken": [], "zooms": []}
BIGGER = "Made for a bigger screen. Best on a laptop."
ON_A_LAPTOP = "Easier on a laptop, next to your agent."
MANY = 12
SCREEN = 844
KEYBOARD = 300


class TestPhoneScreens(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)
		utils.require_runtime()

		owner = utils.make_user("phonescr", "d2tphonescr")
		cls.addClassCleanup(utils.drop_user, owner)
		# Enough of them that My prototypes has its search.
		for n in range(MANY):
			doc = utils.make_prototype(owner, f"d2t-phone-many-{n}", title=f"Leave tracker {n}")
			cls.addClassCleanup(utils.drop_prototype, doc.name)
		slugs = {}
		for name, app in (("low", LOW), ("wide", WIDE), ("framed", FRAMED), ("hidden", HIDDEN)):
			doc = utils.make_prototype(
				owner,
				f"d2t-phone-{name}",
				files={"src/App.vue": app, "src/router.ts": ROUTER},
				title=name.title(),
			)
			cls.addClassCleanup(utils.drop_prototype, doc.name)
			slugs[name] = f"/u/{utils.username_of(owner)}/{doc.slug}"
		frappe.db.commit()

		sid, _ = open_session(owner)
		cls.addClassCleanup(delete_session, sid)
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-phone-screens-")
		os.makedirs(shots, exist_ok=True)
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sid": sid,
			"path": slugs["low"],
			"wide": slugs["wide"],
			"framed": slugs["framed"],
			"hidden": slugs["hidden"],
			"shots": shots,
		}
		run = utils.run_node(SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")
		frappe.db.rollback()

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:9000]

	def at_the_bottom(self, box: dict, bottom: int = SCREEN) -> None:
		self.assertEqual((box["left"], box["width"], box["bottom"]), (0, 390, bottom), self.say())
		self.assertTrue(box["clear"], "what it is about stays in sight above it")
		self.assertEqual((box["bar"], box["pill"]), (False, False), "nothing lies over it")

	def test_every_screen_is_made_for_a_thumb(self):
		for name, seen in self.answer["screens"].items():
			with self.subTest(screen=name):
				self.assertEqual(seen, WELL)

	def test_a_tab_past_the_edge_can_be_reached(self):
		self.assertEqual(self.answer["tabs"], {"before": True, "after": True}, self.say())

	def test_a_comment_stands_at_the_bottom(self):
		seen = self.answer["comment"]
		self.at_the_bottom(seen["box"])
		self.at_the_bottom(seen["typing"], SCREEN - KEYBOARD)
		self.at_the_bottom(seen["sent"])
		self.assertEqual(seen["closed"], {"docks": 0, "bar": True, "back": 0}, self.say())

	def test_the_list_of_comments_has_the_screen_to_itself(self):
		self.assertEqual(self.answer["list"], {"bar": False, "after": {"sheets": 0, "docks": 1}}, self.say())

	def test_notes_need_no_hover(self):
		seen = self.answer["note"]
		self.at_the_bottom(seen["box"])
		self.assertEqual(seen["sheet"], {"title": "Notes", "edit": True, "remove": True, "bar": False})
		self.assertEqual(seen["editing"], {"sheets": 0, "words": "Say who is told"}, self.say())
		self.assertEqual(seen["left"], 0, self.say())

	def test_tweak_has_a_way_out(self):
		seen = self.answer["tweak"]
		self.at_the_bottom(seen["box"])
		self.assertEqual(seen["closed"], {"docks": 0, "bar": True}, self.say())

	def test_every_tool_takes_a_tap_in_safari(self):
		if "webkit" not in self.answer:
			self.skipTest("Playwright's WebKit is not installed")
		self.assertEqual(self.answer["webkit"], {"Comment": 1, "Tweak": 1, "Note": 1})

	def test_a_laptop_is_suggested_once_and_only_on_a_phone(self):
		seen = self.answer["notes"]
		self.assertEqual(
			(seen["agent"], seen["closed"], seen["later"], seen["desk"]), (ON_A_LAPTOP, "", "", "")
		)

	def test_a_design_in_a_desktop_frame_suggests_a_laptop_on_every_iphone(self):
		seen = self.answer["notes"]
		for when in ("now", "older"):
			with self.subTest(browser=when):
				self.assertEqual((seen[f"framed-{when}"], seen[f"hidden-{when}"]), (BIGGER, ""), self.say())

	def test_a_wide_design_and_tweak_suggest_a_laptop(self):
		seen = self.answer["notes"]
		self.assertEqual(seen["wide"], BIGGER)
		self.assertEqual((seen["wideOnADesk"], seen["fits"]), ("", ""))
		self.assertEqual(seen["tweak"], "Tweaking is easier on a laptop.")

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
