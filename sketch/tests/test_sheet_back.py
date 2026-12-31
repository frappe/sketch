# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The browser's Back with a sheet open on a phone closes the sheet and stays on the page (`runtime/shared/backCloses.ts`).

`sheet_back.mjs` walks through it in a real browser, in Chromium and in WebKit: every step says which page is on screen
and what is open over it. Skips when node, Playwright, the web server, a Runtime or the built frontend is absent. A skip
is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import comments
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "sheet_back.mjs"
ROUTER = """export default [
  { path: '/', component: () => import('./pages/Leave.vue') },
  { path: '/team', component: () => import('./pages/Team.vue') },
]
"""
PAGE = '<template><main class="min-h-screen p-4"><h1 class="text-xl">{}</h1></main></template>\n'
FILES = {
	"src/App.vue": "<template><router-view /></template>\n",
	"src/router.ts": ROUTER,
	"src/pages/Leave.vue": PAGE.format("Leave"),
	"src/pages/Team.vue": PAGE.format("Team"),
}
SETTINGS = "/ > Settings"


class TestSheetBack(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)
		utils.require_runtime()

		owner = utils.make_user("sheetback", "d2tsheetback")
		cls.addClassCleanup(utils.drop_user, owner)
		page = utils.make_prototype(owner, "d2t-sheet-back-page", files=FILES, title="Leave, a page")
		cls.addClassCleanup(utils.drop_prototype, page.name)
		page.db_set("is_page", 1)
		doc = utils.make_prototype(owner, "d2t-sheet-back", files=FILES, title="Leave")
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		anchor = {
			"route": "/team",
			"selector": "h1",
			"offset": {"x": 0.5, "y": 0.5},
			"rect": {"x": 16, "y": 16, "w": 358, "h": 24},
		}
		me = comments.commenter(doc.name, "d2tsheetback", owner)
		comments.add_thread(doc.name, me, anchor, "Is this the right page?")
		comments.set_resolved(doc.name, me, comments.add_thread(doc.name, me, anchor, "Done"), True)
		frappe.db.commit()

		sid, _ = open_session(owner)
		cls.addClassCleanup(delete_session, sid)
		cls.path = f"/u/d2tsheetback/{doc.slug}"
		cls.page_path = f"/u/d2tsheetback/{page.slug}"
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sid": sid,
			"path": cls.path,
			"pagePath": cls.page_path,
		}
		run = utils.run_node(SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)

	def assert_walk(self, walk: str, steps: list | dict) -> None:
		self.assertIn("chromium", self.answer)
		for browser in ("chromium", "webkit"):
			if browser in self.answer:
				with self.subTest(browser=browser):
					self.assertEqual(self.answer[browser][walk], steps)

	def test_back_closes_the_sheet_and_the_next_one_leaves(self):
		self.assert_walk("back closes it, then leaves", [SETTINGS, "/", "/feed"])

	def test_back_goes_through_a_sheet_one_page_at_a_time(self):
		self.assert_walk(
			"one page at a time", ["/ > Delete your account?", "/ > Profile", SETTINGS, "/", "/feed"]
		)

	def test_a_sheet_closed_by_hand_leaves_no_entry_behind(self):
		"""One Back after three sheets, one of them two pages deep, and the person is where they came from."""
		self.assert_walk("closed by hand leaves nothing behind", ["/", "/", "/", "/feed"])

	def test_forward_brings_no_sheet_back(self):
		self.assert_walk("forward brings nothing back", ["/", "/", SETTINGS, "/", "/feed"])

	def test_a_reload_with_a_sheet_open(self):
		self.assert_walk("a reload", ["/", "/feed"])

	def test_the_address_of_settings_does_not_come_back(self):
		"""`/settings` opens the sheet itself, again after a reload. Closed, the address goes, and Back does not bring it."""
		once = ["/settings > Settings", "/settings > Settings", "/", "/feed"]
		self.assert_walk("the address of settings", once * 2)

	def test_a_link_still_goes_where_it_goes(self):
		self.assert_walk("a link that closes the sheet", ["/feed", "/", "/feed"])
		self.assert_walk("leaving for another document as it closes", ["/changelog"])

	def test_a_sheet_at_work_stays(self):
		self.assert_walk("at work it stays", ["/ > Rename prototype", "/ > Rename prototype", "/", "/feed"])

	def test_the_sheets_of_the_viewer(self):
		here = self.path
		self.assert_walk(
			"comments in the viewer",
			[
				f"{here} > Comments",
				here,
				f"{here} > Comments > Delete 1 resolved thread?",
				f"{here} > Comments",
				here,
				"/feed",
			],
		)
		self.assert_walk("notes in the viewer", [f"{here} > Notes", here, "/feed"])
		self.assert_walk("share in the viewer", [f"{self.page_path} > Share", self.page_path, "/feed"])

	def test_the_address_of_a_page_says_who_can_open_it(self):
		"""The sheet has an entry of its own, so what it writes in the address is still to reach the page's."""
		link, public = "#/ with its key", "#/ without its key"
		self.assert_walk(
			"the address of a page",
			{
				"back": [link, link, 0],
				"Escape": [public, public, 0],
				"a press outside": [link, link, 0],
				"a wide window": [public, public, 0],
				"a reload": [link, link, 0],
				"another page": ["#/team with its key", "#/team with its key", "Team"],
				"last": "/feed",
			},
		)

	def test_a_comment_on_another_page_is_still_gone_to(self):
		"""The frame goes there after the sheet's entry is gone, or taking that away would bring the frame back."""
		self.assert_walk("a comment on another page", ["Leave", self.path, "Team", "Team", "Leave", "/feed"])

	def test_a_desktop_gets_no_entries(self):
		self.assert_walk("on a desktop", [True, "/feed"])

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [])
