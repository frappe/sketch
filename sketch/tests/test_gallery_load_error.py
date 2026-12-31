# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Prototypes when its lists do not load: an error with Try again, never the first-use screen, in a real browser.

The failures are made in the browser (`gallery_load_error.mjs`), so the server stays as it is. Screenshots go to
`SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the built frontend is absent. A skip is not
a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import sharing
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "gallery_load_error.mjs"
TREE = {"src/App.vue": "<template><h1>Leave</h1></template>\n"}
OWN = "Couldn't load your prototypes"
SHARED = "Couldn't load the prototypes shared with you"


class TestGalleryLoadError(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		users = {}
		for name in ("full", "none", "friend"):
			users[name] = utils.make_user(f"loaderr{name}", f"d2tloaderr{name}")
			cls.addClassCleanup(utils.drop_user, users[name])
		for owner, slug in ((users["full"], "d2t-load-own"), (users["friend"], "d2t-load-shared")):
			doc = utils.make_prototype(owner, slug, files=TREE)
			cls.addClassCleanup(utils.drop_prototype, doc.name)
		sharing.invite(doc, "d2tloaderrfull")
		frappe.db.commit()

		sids = {}
		for name in ("full", "none"):
			sids[name], _ = open_session(users[name])
			cls.addClassCleanup(delete_session, sids[name])
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-load-error-")
		os.makedirs(shots, exist_ok=True)
		setup = {"host": utils.site_host(), "port": utils.webserver_port(), "shots": shots, **sids}
		run = utils.run_node(SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def assert_error(self, case: str, title: str = OWN):
		seen = self.answer[case]
		self.assertEqual((seen["alert"], seen["retries"], seen["cards"]), (title, 1, 0), self.say())
		self.assertEqual((seen["connect"], seen["marks"]), (False, 0), "it is not a new person's screen")

	def test_nothing_loaded_is_an_error_and_not_an_empty_account(self):
		for case in ("wide", "phone", "empty"):
			with self.subTest(case=case):
				self.assert_error(case)
				self.assertEqual(self.answer[case]["tabs"], [], self.say())

	def test_try_again_brings_every_card(self):
		for case in ("wideAfter", "phoneAfter"):
			with self.subTest(case=case):
				seen = self.answer[case]
				self.assertEqual((seen["alert"], seen["line"], seen["cards"]), ("", "", 2), self.say())
				self.assertEqual(seen["tabs"], ["All 2", "Prototypes 1", "Pages 0", "Shared 1"], self.say())

	def test_the_persons_own_list_alone_is_an_error_too(self):
		self.assert_error("own")
		self.assertEqual(self.answer["own"]["tabs"], [], "a count of 0 would not be true")

	def test_what_is_shared_not_loading_keeps_the_persons_own(self):
		seen = self.answer["shared"]
		self.assertEqual(
			(seen["alert"], seen["cards"], seen["line"], seen["retries"]), ("", 1, SHARED, 1), self.say()
		)
		self.assertEqual(seen["tabs"], ["All", "Prototypes 1", "Pages 0", "Shared"], self.say())
		self.assert_error("sharedTab", SHARED)
		self.assertEqual(
			(self.answer["sharedAfter"]["alert"], self.answer["sharedAfter"]["cards"]), ("", 1), self.say()
		)

	def test_a_new_person_gets_first_use_once_the_lists_say_so(self):
		"""An empty answer is the same list the page started with, so it has to count as one."""
		seen = self.answer["emptyAfter"]
		self.assertEqual((seen["alert"], seen["connect"], seen["marks"]), ("", True, 1), self.say())

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
