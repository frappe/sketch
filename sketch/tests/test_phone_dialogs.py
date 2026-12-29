# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Every dialog on a phone is a bottom sheet (`runtime/shared/AppDialog.vue`), in a real browser with touch.

`phone_dialogs.mjs` opens each one from where a person does, uses its main action and closes it: the gallery card's
Rename, Files, History (with Restore and Delete older versions as pages inside it) and Delete, New prototype, the first
use's Start over, and in the Viewer shell the two canvas questions, Delete resolved and Share. Settings has a test of its own
(`test_settings_sheet.py`).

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

from sketch import api, comments, prototype_files, versions
from sketch.tests import test_canvas_delete_variant as canvas
from sketch.tests import test_share_on_page as page
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "phone_dialogs.mjs"
VERSIONS = 100
FILES = 200
LONG_TITLE = (
	"Quarterly procurement approvals and supplier onboarding for the Asia Pacific regional finance team"
)
LONG_FILE = "SupplierOnboardingApprovalMatrixWithEscalationRules.vue"
LONG_LINE = "export const line = '" + "a very long line of source " * 30 + "'\n"
ANCHOR = {
	"route": "/",
	"selector": "body",
	"offset": {"x": 0.5, "y": 0.5},
	"rect": {"x": 0, "y": 0, "w": 1, "h": 1},
}
PEOPLE = 24
APP = "<template>\n  <p>Leave</p>\n</template>\n"


class TestPhoneDialogs(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("phonedlg", "d2tphonedlg")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.fresh = utils.make_user("phonenew", "d2tphonenew")
		cls.addClassCleanup(utils.drop_user, cls.fresh)
		cls.make_prototypes()
		frappe.db.commit()

		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-phone-dialogs-")
		os.makedirs(shots, exist_ok=True)
		owner_sid, csrf = cls.sign_in(cls.owner)
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sid": owner_sid,
			"csrf": csrf,
			"fresh": cls.sign_in(cls.fresh)[0],
			"freshUser": cls.fresh,
			"canvas": {"path": f"/u/{utils.username_of(cls.owner)}/{cls.canvas.slug}"},
			"page": f"/u/{utils.username_of(cls.owner)}/{cls.page.slug}",
			"quietPage": f"/u/{utils.username_of(cls.owner)}/{cls.quiet.slug}",
			"longTitle": LONG_TITLE,
			"longFile": LONG_FILE,
			"shots": shots,
		}
		run = utils.run_node(
			SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup), timeout=900
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")
		frappe.db.rollback()

	@classmethod
	def sign_in(cls, user: str) -> tuple[str, str]:
		sid, csrf = open_session(user)
		cls.addClassCleanup(delete_session, sid)
		return sid, csrf

	@classmethod
	def prototype(cls, title: str, files: dict | None = None, owner: str = ""):
		slug = f"d2t-phone-{frappe.scrub(title).replace('_', '-')[:30]}"
		doc = utils.make_prototype(owner or cls.owner, slug, files=files, title=title)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		return doc

	@classmethod
	def make_prototypes(cls):
		cls.tracker = cls.prototype(
			"Leave tracker",
			{"src/App.vue": APP, "src/pages/Home.vue": APP, "src/data/line.ts": LONG_LINE},
		)
		versions.record_created(cls.tracker, "Created from a prompt")
		changes = [
			{"path": "src/App.vue", "action": "modified"},
			{"path": "src/pages/Home.vue", "action": "added"},
		]
		first = versions.history(cls.tracker.name)[0]
		manifest = json.loads(frappe.db.get_value(versions.VERSION, first["name"], "manifest"))
		older = {path: sha for path, sha in manifest.items() if path != "src/pages/Home.vue"}
		for n in range(2, VERSIONS + 1):
			prompt = f"Request {n}: show who is out this week on the approvals page"
			if n == VERSIONS - 1:
				prompt += ", grouped by team and by region, with the reason under each name" * 4
			versions.record(
				cls.tracker, versions.REQUEST, prompt, changes, manifest if n == VERSIONS else older
			)

		many = {f"src/pages/area-{n % 8}/Screen{n:03}.vue": APP for n in range(FILES - 2)}
		cls.many = cls.prototype(LONG_TITLE, {"src/App.vue": APP, f"src/components/{LONG_FILE}": APP})
		screens = [{"path": path, "content": content} for path, content in many.items()]
		for at in range(0, len(screens), 100):
			prototype_files.write_files(cls.many.name, screens[at : at + 100])
		cls.prototype("Nothing yet")
		cls.prototype("Old name", {"src/App.vue": APP})
		cls.gone = cls.prototype("Throw away", {"src/App.vue": APP})
		cls.started = cls.prototype("Still building", owner=cls.fresh)
		cls.canvas = cls.prototype("Canvas", canvas.TREE)
		versions.record_created(cls.canvas, "Created")
		cls.page = cls.prototype("Shared page", page.TREE)
		frappe.db.set_value("Sketch Prototype", cls.page.name, "is_page", 1)
		# With so few people that the sheet has nothing to scroll: only then does a drag inside it move it.
		cls.quiet = cls.prototype("Quiet page", page.TREE)
		frappe.db.set_value("Sketch Prototype", cls.quiet.name, "is_page", 1)
		with set_user(cls.owner):
			api.invite_editor(cls.quiet.slug, "d2t-guest-of-the-quiet-page@example.com")
			for n in range(PEOPLE):
				api.invite_editor(cls.page.slug, f"d2t-guest{n:02}-of-the-regional-finance-team@example.com")
			actor = comments.commenter(cls.canvas.name, utils.username_of(cls.owner), cls.owner)
			for text in ("First", "Second"):
				thread = comments.add_thread(cls.canvas.name, actor, ANCHOR, text)
				comments.set_resolved(cls.canvas.name, actor, thread, True)

	def say(self) -> str:
		return json.dumps({k: v for k, v in self.answer.items() if k != "fits"}, indent=1)[:9000]

	def one_sheet(self, seen: dict, title: str, buttons: list[str]) -> None:
		self.assertEqual((seen["title"], seen["sheets"], seen["dialogs"]), (title, 1, 1), self.say())
		self.assertEqual(seen["buttons"], buttons, self.say())

	def test_rename(self):
		seen = self.answer["rename"]
		self.one_sheet(seen["asked"], "Rename prototype", ["Rename", "Cancel"])
		self.assertEqual((seen["typing"], seen["after"], seen["renamed"]), (False, 0, 1), self.say())

	def test_deleting_a_prototype(self):
		seen = self.answer["delete"]
		self.one_sheet(seen["asked"], "Delete Throw away?", ["Delete", "Cancel"])
		self.assertEqual((seen["after"], seen["cards"]), (0, 0), self.say())
		self.assertFalse(frappe.db.exists("Sketch Prototype", self.gone.name))

	def test_starting_over(self):
		seen = self.answer["startOver"]
		self.one_sheet(seen["asked"], "Start over?", ["Start over", "Cancel"])
		self.assertEqual(seen["after"], 0, self.say())
		self.assertFalse(frappe.db.exists("Sketch Prototype", self.started.name))

	def test_a_file_is_a_page_over_the_list_of_files(self):
		seen = self.answer["files"]
		self.one_sheet(seen["list"], "Leave tracker files", [])
		self.assertEqual((seen["list"]["back"], seen["list"]["source"]), (0, 0), "the list stands alone")
		self.one_sheet(seen["file"], "line.ts", [])
		self.assertEqual((seen["file"]["back"], seen["file"]["source"]), (1, 1))
		self.assertEqual(
			(seen["after"], seen["focus"], seen["closed"]), ("Leave tracker files", "line.ts", 0)
		)

	def test_code_scrolls_sideways_in_its_own_box(self):
		seen = self.answer["files"]["sideways"]
		self.assertGreater(seen["box"], 100, self.say())
		self.assertGreater(seen["read"], 100, "a finger moves it")
		self.assertEqual((seen["sheet"], seen["moved"]), (0, 0))

	def test_turned_on_its_side_the_tree_has_a_file_beside_it(self):
		self.assertEqual(self.answer["files"]["turned"], {"sheets": 0, "source": 1, "file": "src/App.vue"})

	def test_restore_is_a_page_over_the_history(self):
		seen = self.answer["history"]
		self.one_sheet(seen["list"], "History", [])
		self.assertEqual(seen["count"], f"{VERSIONS} versions")
		self.one_sheet(seen["restore"], "Restore this version?", ["Restore", "Cancel"])
		self.assertEqual((seen["back"], seen["scroll"][0]), ("History", seen["scroll"][1]), self.say())
		self.assertEqual((seen["restored"], seen["recount"]), ("History", f"{VERSIONS + 1} versions"))
		self.assertEqual(versions.history(self.tracker.name)[-1]["sequence"], self.answer["prune"]["oldest"])

	def test_nothing_interrupts_a_restore(self):
		held = {"title": "Restore this version?", "dialogs": 1}
		self.assertEqual(self.answer["history"]["busy"], {"swipe": held, "outside": held, "backOff": True})

	def test_deleting_older_versions_is_a_page_too(self):
		seen = self.answer["prune"]
		self.assertEqual(
			(seen["asked"]["title"], seen["asked"]["dialogs"]), ("Delete older versions?", 1), self.say()
		)
		self.assertRegex(seen["asked"]["buttons"][0], r"^Delete \d+ versions$")
		self.assertEqual((seen["after"], seen["closed"]), ("History", 0), self.say())

	def test_new_prototype_is_one_page_with_steps(self):
		seen = self.answer["new"]
		self.one_sheet(seen["choose"], "New prototype", [])
		self.assertEqual(seen["choose"]["back"], 0)
		self.one_sheet(seen["what"], "New prototype", ["Next", "Copy prompt"])
		self.one_sheet(seen["who"], "New prototype", ["Next", "Copy prompt", "Skip"])
		self.assertEqual(seen["typed"], "A leave tracker", "Back is one step, with what was typed")
		self.one_sheet(seen["ready"], "New prototype", ["Copy prompt"])
		self.assertEqual((seen["copied"], seen["start"], seen["closed"]), ("Copied", 0, 0), self.say())
		self.assertEqual(seen["top"], [0, 0, 0, 0], "every step starts at its top")

	def test_the_main_action_stands_on_the_keyboard(self):
		for size, seen in self.answer["keyboard"].items():
			with self.subTest(size=size):
				self.assertLessEqual(seen["main"], seen["room"], self.say())
				self.assertGreaterEqual(seen["field"], 44, "and there is room to see what is typed")

	def test_deleting_a_variant_in_the_shell(self):
		seen = self.answer["variant"]
		self.one_sheet(seen["asked"], "Delete “Totals”?", ["Delete", "Cancel"])
		self.assertTrue(seen["asked"]["inShell"], "in the toolbar's own layer")
		self.assertEqual(seen["cancelled"], 0)
		self.one_sheet(seen["keep"], "Keep only “Bars”?", ["Keep only this", "Cancel"])
		self.assertEqual((seen["after"], seen["said"]), (0, 1), self.say())

	def test_deleting_resolved_comments_in_the_shell(self):
		seen = self.answer["resolved"]
		self.assertEqual(seen["asked"]["title"], "Delete 2 resolved threads?", self.say())
		self.assertEqual(seen["asked"]["buttons"], ["Delete", "Cancel"])
		self.assertTrue(seen["asked"]["inShell"])
		self.assertEqual(seen["after"], 0)
		self.assertEqual(comments.list_threads(self.canvas.name), [])

	def test_sharing_a_page(self):
		seen = self.answer["share"]
		self.one_sheet(seen["asked"], "Share", ["Copy link"])
		self.assertTrue(seen["asked"]["inShell"] and seen["menuInShell"], self.say())
		self.assertFalse(seen["typing"], "no keyboard comes up by itself")
		self.assertEqual(seen["people"], PEOPLE + 1)
		self.assertGreater(seen["room"], 400, "the people scroll with the sheet")
		self.assertEqual((seen["access"], seen["copied"], seen["closed"]), ("Public", True, 0), self.say())

	def test_a_sheet_does_not_follow_a_mouse_that_opened_a_list_on_it(self):
		self.with_a_mouse("chromium", finger=0)

	def test_a_sheet_does_not_follow_a_mouse_in_webkit(self):
		if "webkit" not in self.answer["mouse"]:
			self.skipTest("Playwright's WebKit is not installed")
		self.with_a_mouse("webkit")

	def with_a_mouse(self, browser: str, **more):
		still = {"followed": [0, 0, 0], "pulled": 60, "sprang": 0, "closed": 0}
		self.assertEqual(self.answer["mouse"][browser], still | more)

	def test_there_is_no_way_past_signing_in(self):
		seen = self.answer["signedOut"]
		self.one_sheet(seen["asked"], "You're signed out.", ["Sign in"])
		self.assertEqual(seen["asked"]["back"], 0)
		self.assertEqual((seen["after"], seen["left"]), (seen["asked"], "/login"), self.say())

	def test_a_toast_stands_at_the_top_while_a_sheet_is_up(self):
		seen = self.answer["toast"]
		for place in ("app", "shell"):
			with self.subTest(place=place):
				self.assertLessEqual(seen[place]["top"], 20, self.say())
				self.assertGreaterEqual(seen[place]["top"], 0)
		self.assertTrue(seen["stays"], "it does not jump when the sheet goes")
		self.assertGreater(seen["later"], 700, "and the next one is at the bottom again")

	def test_every_page_fits_its_screen(self):
		for name, seen in self.answer["fits"].items():
			with self.subTest(page=name):
				self.assertEqual(seen, {"sideways": False, "out": [], "tall": True, "short": False})

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
