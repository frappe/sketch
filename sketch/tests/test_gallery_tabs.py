# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The gallery's tabs "All · Prototypes · Pages · Shared", in a real browser: what each holds, and the address.

`gallery_tabs.mjs` loads My prototypes as three people. The page opens on All (no parameter), and so does an old
`?tab=mine`. Every card is in exactly one of the other three: a Page of one's own is under Pages only. The tabs show
from the first prototype, so a person with no page and nothing shared still finds both, and each says what will show
there. A pick goes into the address, so a reload keeps it.

Screenshots go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the built frontend is
absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user

from sketch import api, versions
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "gallery_tabs.mjs"
TREE = {
	"src/App.vue": "<template>\n  <div class='p-8'>Hello</div>\n</template>\n",
	"src/router.ts": "export default []\n",
}
EMPTY_OWN = "No prototypes of your own yet"
EMPTY_PAGES = "No pages yet"
EMPTY_SHARED = "No shared prototypes yet"


class TestGalleryTabs(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		cls.both = utils.make_user("tabboth", "d2ttabboth")
		cls.addClassCleanup(utils.drop_user, cls.both)
		cls.shared_only = utils.make_user("tabshared", "d2ttabshared")
		cls.addClassCleanup(utils.drop_user, cls.shared_only)
		cls.own_only = utils.make_user("tabown", "d2ttabown")
		cls.addClassCleanup(utils.drop_user, cls.own_only)

		# "both" owns one; "own-only" owns one and a Page, and invites "both" and "shared-only" to it.
		mine = utils.make_prototype(cls.both, "d2t-tabs-mine", files=TREE, title="Both's own")
		cls.addClassCleanup(utils.drop_prototype, mine.name)
		theirs = utils.make_prototype(cls.own_only, "d2t-tabs-theirs", files=TREE, title="Shared one")
		cls.addClassCleanup(utils.drop_prototype, theirs.name)
		page = utils.make_prototype(cls.own_only, "d2t-tabs-page", files=TREE, title="A page")
		cls.addClassCleanup(utils.drop_prototype, page.name)
		frappe.db.set_value("Sketch Prototype", page.name, "is_page", 1)
		for doc in (mine, theirs, page):
			versions.record_created(doc, "Created")
		with set_user(cls.own_only):
			for user in (cls.both, cls.shared_only):
				api.invite_editor(theirs.slug, utils.username_of(user))
		frappe.db.commit()

		sids = []
		for user in (cls.both, cls.shared_only, cls.own_only):
			sid, _ = open_session(user)
			cls.addClassCleanup(delete_session, sid)
			sids.append(sid)
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-tabs-")
		os.makedirs(shots, exist_ok=True)

		run = utils.run_node(
			SCRIPT,
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			*sids,
			shots,
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		with open(os.path.join(shots, "tabs-answer.json"), "w") as out:
			json.dump(cls.answer, out, indent=1)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def assert_shows(self, case: str, tab: str, cards: int, empty: str = ""):
		d = self.answer[case]
		self.assertEqual((d["selected"], d["cards"], d["empty"]), (tab, cards, empty), self.say())

	def test_the_page_opens_on_all_in_its_order_with_counts(self):
		self.assert_shows("bothDefault", "All", 2)
		self.assertEqual(
			self.answer["bothDefault"]["tabs"], ["All 2", "Prototypes 1", "Pages 0", "Shared 1"], self.say()
		)

	def test_each_tab_holds_its_own(self):
		self.assert_shows("bothAll", "All", 2)
		self.assert_shows("bothPrototypes", "Prototypes", 1)
		self.assert_shows("bothShared", "Shared", 1)

	def test_a_page_is_under_pages_and_not_under_prototypes(self):
		self.assertEqual(
			self.answer["ownOnlyDefault"]["tabs"], ["All 2", "Prototypes 1", "Pages 1", "Shared 0"], self.say()
		)
		self.assert_shows("ownOnlyDefault", "All", 2)
		self.assert_shows("ownOnlyPages", "Pages", 1)

	def test_an_old_tab_mine_link_shows_all(self):
		self.assert_shows("bothMine", "All", 2)

	def test_a_pick_goes_in_the_address_and_a_reload_keeps_it(self):
		self.assertEqual(
			self.answer["bothReload"],
			{
				"Shared": {"search": "?tab=shared", "after": "Shared"},
				"Pages": {"search": "?tab=pages", "after": "Pages"},
				"Prototypes": {"search": "?tab=prototypes", "after": "Prototypes"},
				"All": {"search": "", "after": "All"},
			},
			self.say(),
		)

	def test_a_tab_with_nothing_says_so(self):
		self.assert_shows("bothPages", "Pages", 0, EMPTY_PAGES)
		self.assert_shows("sharedOnlyPrototypes", "Prototypes", 0, EMPTY_OWN)
		self.assert_shows("ownOnlyStaleShared", "Shared", 0, EMPTY_SHARED)

	def test_nothing_of_your_own_opens_on_what_is_shared(self):
		self.assert_shows("sharedOnlyDefault", "All", 1)
		self.assertFalse([s for s in self.answer["sharedOnlyDefault"]["seen"] if EMPTY_OWN in s], self.say())

	def test_the_four_tabs_fit_a_phone(self):
		self.assertEqual(self.answer["phoneWidth"], 390, self.say())
		self.assertLessEqual(self.answer["phoneTabsEnd"], 390, self.say())

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
