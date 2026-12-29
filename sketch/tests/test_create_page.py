# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""create_page: one call from a .vue file to a committed private Prototype, looked at, with its link.

The check service is replaced here, so each answer it can give has a case:
fine, an error on the page, busy, down, and a failure of its own. The last class
asks the real service, and skips when it is not running.
"""

import os
from unittest.mock import patch

import frappe
import requests
from frappe.tests import IntegrationTestCase

from sketch import checkd, pages, prototype_files, versions
from sketch.mcp import skills, tools
from sketch.tests import utils

PAGE = """<script setup lang="ts">
import { Heading, PageLayout } from 'sketch:page'
import { waits } from '../data'
</script>

<template>
  <PageLayout>
    <template #header><Heading :level="1">{{ waits }} riders waited too long</Heading></template>
  </PageLayout>
</template>
"""
DATA = {"path": "src/data.ts", "content": "export const waits = 96\n"}
BROKEN = "<template><p>{{ nobody.name }}</p></template>\n"


def broken_wire(doc, **options):
	checkd.release_slot()
	frappe.throw("Connection broken", checkd.Unavailable)


def answer(status: str = "ok", errors: list | None = None):
	"""A stand-in for `checkd.run`: it gives the slot back, as `run` does, and names the width it was asked for."""

	def run(doc, viewport=None, **options):
		checkd.release_slot()
		shot = {"route": "/", "viewport": viewport, "full_page": True, "png_base64": "aGk="}
		return {
			"status": status,
			"errors": errors or [],
			"consoleErrors": [],
			"visited": ["/"],
			"screenshots": [shot],
		}

	return run


def in_turn(*runs):
	"""One stand-in per width."""
	left = iter(runs)
	return lambda doc, **options: next(left)(doc, **options)


class CreatePageCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.owner = utils.make_user("page", "d2tpage")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.addClassCleanup(frappe.set_user, "Administrator")

	def setUp(self):
		super().setUp()
		frappe.set_user(self.owner)
		self.addCleanup(frappe.set_user, "Administrator")
		self.free_the_slot()
		self.addCleanup(self.free_the_slot)

	def free_the_slot(self):
		frappe.local.sketch_check_slot = None
		frappe.cache().delete(checkd.slot_key(self.owner))

	def create(self, run=None, **arguments) -> dict:
		arguments = {
			"name": "Night bus waits",
			"prompt": "Write up the night buses",
			"vue": PAGE,
			"files": [DATA],
			**arguments,
		}
		with patch.object(checkd, "run", side_effect=run or answer()) as self.run:
			return tools.call_tool("create_page", arguments)

	def made(self, reply: dict) -> dict:
		self.assertFalse(reply["isError"], reply["content"][0]["text"])
		return reply["structuredContent"]

	def trees(self) -> str:
		return frappe.get_site_path(*prototype_files.ROOT)

	def owned(self) -> int:
		return frappe.db.count("Sketch Prototype", {"owner": self.owner})


class TestCreatePage(CreatePageCase):
	def test_one_call_saves_checks_commits_and_links(self):
		reply = self.create()
		page = self.made(reply)

		tree = prototype_files.read_files(
			page["id"], ["src/App.vue", "src/router.ts", pages.PAGE, "src/data.ts"]
		)
		self.assertEqual(
			{f["path"]: f["content"] for f in tree},
			{**pages.SETUP, pages.PAGE: PAGE, "src/data.ts": DATA["content"]},
		)
		self.assertTrue(page["committed"])
		self.assertEqual(page["check"]["status"], "ok")
		self.assertEqual(page["page"], pages.PAGE)
		self.assertEqual(versions.pending_count(page["id"]), 0)
		self.assertEqual(
			frappe.get_all("Sketch Prototype Version", {"prototype": page["id"]}, pluck="prompt"),
			["Write up the night buses"],
		)
		self.assertTrue(page["url"].endswith(f"/u/d2tpage/{page['slug']}"), page["url"])
		self.assertIn(page["url"], reply["content"][0]["text"])

	def test_the_reply_holds_a_picture_at_both_widths(self):
		reply = self.create()

		self.assertEqual([call.kwargs["viewport"]["width"] for call in self.run.call_args_list], [1280, 390])
		self.assertEqual(sum(block["type"] == "image" for block in reply["content"]), 2)
		self.assertNotIn("screenshots", reply["structuredContent"]["check"])

	def test_a_page_starts_private(self):
		page = self.made(self.create())

		self.assertIs(page["is_public"], False)
		self.assertEqual(frappe.db.get_value("Sketch Prototype", page["id"], "access"), "invited")

	def test_the_same_name_makes_a_second_page(self):
		first, second = self.made(self.create()), self.made(self.create())

		self.assertNotEqual(first["slug"], second["slug"])

	# ------------------------------------------------------- an error on the page

	def test_a_broken_page_is_kept_and_not_committed(self):
		error = {
			"kind": "vue",
			"message": "Cannot read properties of undefined",
			"file": pages.PAGE,
			"line": 1,
			"column": 1,
		}
		reply = self.create(answer("errors", [error]), vue=BROKEN)
		page = self.made(reply)

		self.assertIs(page["committed"], False)
		self.assertEqual(page["check"]["errors"], [error])
		text = reply["content"][0]["text"]
		self.assertIn(error["message"], text)
		self.assertIn("edit_file", text)
		self.assertEqual(self.run.call_count, 1, "a second width would only repeat the error")
		self.assertEqual(frappe.db.count("Sketch Prototype Version", {"prototype": page["id"]}), 0)
		self.assertEqual(prototype_files.read_files(page["id"], [pages.PAGE])[0]["content"], BROKEN)

		fixed = tools.call_tool(
			"edit_file",
			{
				"prototype": page["slug"],
				"path": pages.PAGE,
				"old_string": "nobody.name",
				"new_string": "'Nobody'",
			},
		)
		self.assertFalse(fixed["isError"], fixed["content"][0]["text"])
		done = tools.call_tool("commit", {"prototype": page["slug"], "prompt": "Write up the night buses"})
		self.assertEqual(done["structuredContent"]["sequence"], 1)

	# ---------------------------------------------------- nobody could look at it

	def assert_unseen(self, reply: dict, reason: str):
		page = self.made(reply)
		self.assertIs(page["committed"], True)
		self.assertIsNone(page["check"])
		self.assertIn("Nobody has looked at it yet", page["message"])
		self.assertIn(reason, page["message"])
		self.assertEqual(frappe.db.count("Sketch Prototype Version", {"prototype": page["id"]}), 1)

	def test_the_check_service_is_down(self):
		with patch.object(checkd, "URL", "http://127.0.0.1:9/check"):
			self.assert_unseen(self.create(checkd.run), "not running")

	def test_another_check_is_running(self):
		checkd.claim_slot()
		# The other check is another request, and another request holds no flag.
		frappe.local.sketch_check_slot = None

		self.assert_unseen(self.create(), "already running")
		self.run.assert_not_called()

	def test_the_connection_breaks(self):
		fault = requests.exceptions.ChunkedEncodingError("Connection broken")
		with patch.object(requests, "post", side_effect=fault):
			self.assert_unseen(self.create(checkd.run), "Connection broken")

	def test_the_service_fails_on_its_own(self):
		"""checkd answers its own failure as a report with one error, which is no error on the page."""
		fault = {"kind": "checkd", "message": "the check took too long"}
		self.assert_unseen(self.create(answer("boot-failed", [fault])), "the check took too long")

	def test_the_reply_names_every_size_nobody_saw(self):
		page = self.made(self.create(broken_wire))

		self.assertIn("looked at it yet at 1280x800 and at 390x844: Connection broken.", page["message"])
		self.assertIn("Call check with screenshot at 1280x800 and at 390x844", page["message"])

	def test_only_the_phone_width_was_not_seen(self):
		"""The laptop's picture is no word about the phone, so the reply must not call the page checked."""

		def another_check(doc, **options):
			"""The first width is fine, and another request of the account takes the slot it gives back."""
			report = answer()(doc, **options)
			checkd.claim_slot()
			frappe.local.sketch_check_slot = None
			return report

		busy = answer("boot-failed", [{"kind": "checkd", "message": "the check service is busy"}])
		cases = {
			"already running": lambda: another_check,
			"Connection broken": lambda: in_turn(answer(), broken_wire),
			"the check service is busy": lambda: in_turn(answer(), busy),
		}
		for reason, run in cases.items():
			with self.subTest(reason):
				self.free_the_slot()
				reply = self.create(run())
				page = self.made(reply)

				self.assertIs(page["committed"], True)
				self.assertEqual(page["check"]["status"], "ok")
				self.assertEqual(sum(block["type"] == "image" for block in reply["content"]), 1)
				self.assertRegex(page["message"], f"Nobody has looked at it yet at 390x844: .*{reason}")
				self.assertIn("Call check with screenshot at 390x844", page["message"])
				self.assertNotIn("checked and committed", page["message"])

	def test_a_page_that_hangs_while_it_draws_was_not_seen(self):
		"""The walk leaves such a page and answers "ok" with no route visited."""
		skipped = [{"route": "/", "reason": "the check ran out of time with this route open: pass it alone"}]

		def stuck(doc, **options):
			return {**answer()(doc, **options), "visited": [], "skipped": skipped, "screenshots": []}

		reply = self.create(stuck)
		self.assert_unseen(reply, "ran out of time with this route open")
		self.assertIn("The page itself may be what hangs", reply["content"][0]["text"])

	def test_a_timeout_says_the_page_may_be_what_hangs(self):
		"""A slow server gives the same answer, so the page is committed either way."""
		ways = {
			"the check did not finish in 30000 ms": True,
			"page.waitForFunction: Timeout 29870ms exceeded.": True,
			"the check service is busy": False,
		}
		for message, hangs in ways.items():
			with self.subTest(message):
				reply = self.create(answer("boot-failed", [{"kind": "checkd", "message": message}]))
				self.assert_unseen(reply, message)
				self.assertEqual("The page itself may be what hangs" in reply["content"][0]["text"], hangs)

		with patch.object(requests, "post", side_effect=requests.exceptions.ReadTimeout()):
			self.assertIn("The page itself may be what hangs", self.made(self.create(checkd.run))["message"])

	def test_an_error_at_the_phone_width_is_an_error(self):
		error = {"kind": "vue", "message": "No room for the chart"}
		page = self.made(self.create(in_turn(answer(), answer("errors", [error]))))

		self.assertIs(page["committed"], False)
		self.assertEqual(page["check"]["errors"], [error])

	# --------------------------------------------------------- what it refuses

	def test_a_refused_call_leaves_nothing(self):
		before = self.owned()
		folders = set(os.listdir(self.trees()))
		cases = (
			("vue", {"files": [{"path": pages.PAGE, "content": "x"}]}),
			("src/App.vue", {"files": [{"path": "src/App.vue", "content": "x"}]}),
			("src/router.ts", {"files": [{"path": "./src//router.ts", "content": "x"}]}),
			("Sketch writes it", {"files": [{"path": "src\\App.vue", "content": "x"}]}),
			("Sketch writes it", {"files": [{"path": " src\\router.ts", "content": "x"}]}),
			("pass the page as `vue`", {"files": [{"path": "src\\pages\\Page.vue", "content": "x"}]}),
			("must not contain '..'", {"files": [{"path": "src/../src/router.ts", "content": "x"}]}),
			("Path must not", {"files": [{"path": "../outside.ts", "content": "x"}]}),
			("at most", {"vue": "x" * (prototype_files.MAX_FILE_BYTES + 1)}),
			("prompt", {"prompt": "  "}),
			("Title", {"name": "  "}),
			("vue", {"vue": ""}),
			("use only", {"html": "<p>"}),
		)
		for word, arguments in cases:
			with self.subTest(arguments=str(arguments)[:80]):
				reply = self.create(**arguments)
				self.assertTrue(reply["isError"], reply)
				self.assertIn(word, reply["content"][0]["text"])
				self.run.assert_not_called()
		self.assertEqual(self.owned(), before)
		self.assertEqual(set(os.listdir(self.trees())), folders)

	def test_a_page_is_an_ordinary_prototype(self):
		page = self.made(self.create())
		listed = tools.call_tool("list_prototypes", {})["structuredContent"]["prototypes"]

		self.assertIn(page["slug"], [p["slug"] for p in listed])
		shared = tools.call_tool("set_public", {"prototype": page["slug"], "is_public": True})
		self.assertFalse(shared["isError"], shared["content"][0]["text"])


class TestCreatePageForReal(CreatePageCase):
	"""The same call against the running check service."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()
		utils.require_checkd()

	def create(self, **arguments) -> dict:
		with patch.object(checkd, "URL", utils.CHECKD_URL):
			return tools.call_tool(
				"create_page",
				{"name": "Real page", "prompt": "Write it", "vue": PAGE, "files": [DATA], **arguments},
			)

	def test_a_page_renders(self):
		reply = self.create()
		page = self.made(reply)

		self.assertEqual((page["check"]["status"], page["check"]["errors"]), ("ok", []))
		self.assertTrue(page["committed"])
		self.assertEqual(sum(block["type"] == "image" for block in reply["content"]), 2)

	def test_a_broken_page_returns_its_error(self):
		page = self.made(self.create(vue=BROKEN))

		self.assertIs(page["committed"], False)
		self.assertTrue(page["check"]["errors"], page["check"])

	def test_the_example_in_the_skill_renders(self):
		"""An agent copies it, so it must work as written."""
		text = skills.file_text("page/SKILL.md")
		example = text.split("```vue\n")[1].split("```")[0]
		page = self.made(self.create(vue=example, files=[]))

		self.assertEqual((page["check"]["status"], page["check"]["errors"]), ("ok", []))
		# A page keeps the page skill's own sizes: the rules for app screens say nothing about it.
		self.assertEqual(page["check"]["looks"], [])
