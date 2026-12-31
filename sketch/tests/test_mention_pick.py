# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A person picked from the @ list in a comment with a press, by mouse and by thumb (`runtime/shell/MentionField.vue`).

The page under a comment lets presses through to the design, and the list is drawn there: a press on a name has to reach
the list. Skips when node, Playwright, the web server, a Runtime or the built frontend is absent. A skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import sharing
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "mention_pick.mjs"
APP = '<template><main class="p-4"><h1 class="text-xl">Leave</h1><p class="mt-40">Approve leave</p></main></template>\n'


class TestMentionPick(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)
		utils.require_runtime()

		owner = utils.make_user("mentpick", "d2tmentpick")
		cls.addClassCleanup(utils.drop_user, owner)
		friend = utils.make_user("mentfriend", "d2tmentfriend")
		cls.addClassCleanup(utils.drop_user, friend)
		doc = utils.make_prototype(
			owner, "d2t-mention-pick", files={"src/App.vue": APP, "src/router.ts": "export default []\n"}
		)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		sharing.invite(doc, "d2tmentfriend")
		frappe.db.commit()
		cls.friend = frappe.db.get_value("User", friend, "full_name")

		sid, _ = open_session(owner)
		cls.addClassCleanup(delete_session, sid)
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sid": sid,
			"path": f"/u/{utils.username_of(owner)}/{doc.slug}",
		}
		run = utils.run_node(SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")
		frappe.db.rollback()

	def test_a_press_on_a_name_writes_it_and_the_caret_follows(self):
		self.assertIn("chromium-390", self.answer)
		for name, seen in self.answer.items():
			with self.subTest(browser=name):
				words = f"Ask @{self.friend} "
				self.assertEqual(seen, {"list": 0, "words": words, "after": f"{words}first"})
