# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Design systems: a Sketch Prototype row of kind System whose `src/system/` other Prototypes use.

The rules this file holds:

- `system` names a System the Prototype's owner owns or was invited to. A System uses none.
- A System is in no list of prototypes, counts toward the cap, is never public, and only its
  owner changes it.
- A Prototype with a system renders on the system's Pin and cannot move its own.
- The system's `src/system/**` is laid over the Prototype for every reader that renders or
  hands out the tree, never for the card's count, and the Prototype cannot write there.
- An edit to the system moves the Prototype's revision and refreshes its card.
- A Prototype with no system is exactly as before.
"""

import io
import zipfile
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import (
	annotations,
	api,
	events,
	feed,
	prototype,
	prototype_files,
	thumbnails,
	variant_default,
	versions,
	viewer_api,
)
from sketch.mcp import tools
from sketch.tests import utils
from sketch.viewer import SketchViewerRenderer

BUTTON = '<template><button class="sys-button"><slot /></button></template>\n'

#: The fixture system: three files under src/system/, and a viewer page of its own.
SYSTEM_FILES = {
	"src/system/index.ts": "import './tokens.css'\nexport { default as Button } from './atoms/Button.vue'\n",
	"src/system/tokens.css": ":root { --sys-accent: #0a7; }\n",
	"src/system/atoms/Button.vue": BUTTON,
	"src/App.vue": "<template><RouterView /></template>\n",
	"src/router.ts": "export default [{ path: '/', component: () => import('./pages/Overview.vue') }]\n",
	"src/pages/Overview.vue": "<template><p>Overview</p></template>\n",
}

HOME = """<script setup>
import Button from '../system/atoms/Button.vue'
</script>

<template><Button>Save</Button></template>
"""

FILES = {
	"src/App.vue": "<template><RouterView /></template>\n",
	"src/router.ts": "export default [{ path: '/', component: () => import('./pages/Home.vue') }]\n",
	"src/pages/Home.vue": HOME,
}

OVERLAY = sorted(p for p in SYSTEM_FILES if p.startswith("src/system/"))


def make_system(owner: str, slug: str, files: dict | None = None):
	with set_user(owner):
		doc = frappe.new_doc("Sketch Prototype")
		doc.title = slug
		doc.slug = slug
		doc.kind = prototype.KIND_SYSTEM
		doc.insert(ignore_permissions=True)

	prototype_files.write_files(
		doc.name, [{"path": p, "content": c} for p, c in (files or SYSTEM_FILES).items()]
	)
	frappe.db.commit()
	return doc


def use(doc, system: str | None):
	"""Point a Prototype at a design system, as its owner."""
	with set_user(doc.owner):
		doc.reload()
		doc.system = system
		doc.save(ignore_permissions=True)
	frappe.db.commit()
	return doc


class SystemCase(IntegrationTestCase):
	"""An owner with a system and a Prototype that uses it, a teammate and a stranger."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.owner = utils.make_user("dsown", "d2tdsown")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.mate = utils.make_user("dsmate", "d2tdsmate")
		cls.addClassCleanup(utils.drop_user, cls.mate)
		cls.stranger = utils.make_user("dsstr", "d2tdsstr")
		cls.addClassCleanup(utils.drop_user, cls.stranger)

	def setUp(self):
		super().setUp()
		self.system = make_system(self.owner, "d2t-ds-system")
		self.addCleanup(utils.drop_prototype, self.system.name)
		self.doc = utils.make_prototype(self.owner, "d2t-ds-proto", files=FILES)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		use(self.doc, self.system.name)

	def agent(self, user, tool, **args):
		with set_user(user):
			return tools.call_tool(tool, args)

	def refused(self, reply) -> str:
		self.assertTrue(reply["isError"], reply["content"][0]["text"])
		return reply["content"][0]["text"]

	def ok(self, reply):
		self.assertFalse(reply["isError"], reply["content"][0]["text"])
		return reply

	def invite(self, doc, user):
		with set_user(doc.owner):
			api.invite_editor(doc.slug, utils.username_of(user))
		frappe.db.commit()

	def frame(self, doc):
		renderer = SketchViewerRenderer(path=f"u/{utils.username_of(doc.owner)}/{doc.slug}")
		with set_user(doc.owner):
			self.assertTrue(renderer.can_render())
			return renderer.frame_payload()

	def address(self):
		return f"d2tdsown/{self.system.slug}"


class TestTheLink(SystemCase):
	def test_a_prototype_uses_a_system_of_its_owner(self):
		self.assertEqual(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"), self.system.name)

	def test_the_link_must_name_a_system(self):
		plain = utils.make_prototype(self.owner, "d2t-ds-plain")
		self.addCleanup(utils.drop_prototype, plain.name)
		with self.assertRaisesRegex(frappe.ValidationError, "is not a design system"):
			use(self.doc, plain.name)

	def test_a_system_never_uses_a_system(self):
		other = make_system(self.owner, "d2t-ds-other")
		self.addCleanup(utils.drop_prototype, other.name)
		with self.assertRaisesRegex(frappe.ValidationError, "cannot use another design system"):
			use(other, self.system.name)

	def test_a_strangers_system_is_refused_and_an_invite_lets_it_in(self):
		theirs = utils.make_prototype(self.stranger, "d2t-ds-theirs", files=FILES)
		self.addCleanup(utils.drop_prototype, theirs.name)
		with self.assertRaises(frappe.PermissionError):
			use(theirs, self.system.name)

		self.invite(self.system, self.stranger)
		use(theirs, self.system.name)
		self.assertEqual(frappe.db.get_value("Sketch Prototype", theirs.name, "system"), self.system.name)

	def test_the_kind_is_set_once(self):
		with set_user(self.owner):
			self.system.reload()
			self.system.kind = prototype.KIND_PROTOTYPE
			with self.assertRaises(frappe.ValidationError):
				self.system.save(ignore_permissions=True)


class TestListings(SystemCase):
	def test_the_gallery_lists_no_system(self):
		with set_user(self.owner):
			names = [row["name"] for row in api.list_prototypes()]
		self.assertIn(self.doc.name, names)
		self.assertNotIn(self.system.name, names)

	def test_the_feed_lists_no_system_even_one_marked_public(self):
		# set_public refuses a system; the feed holds even against a row written past that.
		frappe.db.set_value("Sketch Prototype", self.system.name, "is_public", 1)
		frappe.db.set_value("Sketch Prototype", self.doc.name, "is_public", 1)
		for read in (feed.batch, feed.popular_batch):
			rows, _cursor = read(48, "", "d2t-ds", "d2tdsown")
			self.assertEqual([row.name for row in rows], [self.doc.name], read.__name__)

		(owner,) = [row for row in feed.owners() if row["username"] == "d2tdsown"]
		self.assertEqual(owner["count"], 1)

	def test_shared_and_conversations_list_no_system(self):
		theirs = utils.make_prototype(self.owner, "d2t-ds-shared", files=FILES)
		self.addCleanup(utils.drop_prototype, theirs.name)
		self.invite(self.system, self.mate)
		self.invite(theirs, self.mate)
		with set_user(self.mate):
			self.assertEqual([row["name"] for row in api.shared_prototypes()], [theirs.name])
			with patch("sketch.comments.conversations", return_value=[self.system.name, theirs.name]):
				self.assertEqual([row["name"] for row in api.conversations()], [theirs.name])

	def test_the_agent_lists_no_system(self):
		self.invite(self.system, self.mate)
		for user, expected in ((self.owner, {self.doc.name}), (self.mate, set())):
			reply = self.ok(self.agent(user, "list_prototypes"))
			ids = {row["id"] for row in reply["structuredContent"]["prototypes"]}
			self.assertNotIn(self.system.name, ids, user)
			self.assertTrue(expected <= ids, user)

	def test_a_system_is_no_prototype_made(self):
		with patch.object(events, "record") as record:
			other = make_system(self.owner, "d2t-ds-event")
			self.addCleanup(utils.drop_prototype, other.name)
		made = [c for c in record.call_args_list if c.args and c.args[0] == events.PROTOTYPE_CREATED]
		self.assertEqual(made, [])

	def test_a_system_counts_toward_the_cap(self):
		# The owner holds two rows now: the system and the prototype.
		with patch.object(prototype, "MAX_PROTOTYPES_PER_USER", 2):
			with set_user(self.owner), self.assertRaisesRegex(frappe.ValidationError, "limit of 2"):
				prototype.create("d2t-ds-third")


class TestOwnerOnly(SystemCase):
	def test_a_system_is_never_public(self):
		with set_user(self.owner), self.assertRaisesRegex(frappe.ValidationError, "can't be public"):
			api.set_public(self.system.slug, True)
		self.refused(self.agent(self.owner, "set_public", prototype=self.system.slug, is_public=True))
		self.assertEqual(frappe.db.get_value("Sketch Prototype", self.system.name, "is_public"), 0)

	def test_someone_it_is_shared_with_reads_it_and_changes_nothing(self):
		self.invite(self.system, self.mate)
		ref = self.address()
		reply = self.ok(
			self.agent(self.mate, "read_files", prototype=ref, paths=["src/system/atoms/Button.vue"])
		)
		self.assertEqual(reply["structuredContent"]["files"][0]["content"], BUTTON)

		# Their own variants folder is where an invited editor may write on a Prototype; not on a system.
		folder = "src/variants/@d2tdsmate/"
		prototype_files.write_files(self.system.name, [{"path": folder + "b.vue", "content": "<template/>"}])
		for tool, args in (
			("write_files", {"files": [{"path": folder + "a.vue", "content": "<template/>"}]}),
			("edit_file", {"path": folder + "b.vue", "old_string": "<template/>", "new_string": "<p/>"}),
			("delete_file", {"path": folder + "b.vue"}),
		):
			text = self.refused(self.agent(self.mate, tool, prototype=ref, **args))
			self.assertIn("Only the owner can change a design system", text, tool)

		with set_user(self.mate), self.assertRaises(frappe.PermissionError):
			annotations.save(self.system.name, '{"notes": []}', 0, editor=self.mate)
		self.assertEqual(
			prototype_files.read_tree(self.system.name), {**SYSTEM_FILES, folder + "b.vue": "<template/>"}
		)

	def test_the_owner_still_changes_it(self):
		self.ok(
			self.agent(
				self.owner,
				"edit_file",
				prototype=self.system.slug,
				path="src/system/tokens.css",
				old_string="#0a7",
				new_string="#f00",
			)
		)


class TestPin(SystemCase):
	def test_a_prototype_renders_on_the_systems_pin(self):
		pins = prototype.available_pins()
		if len(pins) < 2:
			self.skipTest("needs two built Runtimes")

		newest, older = pins[0], pins[1]
		self.assertEqual(self.doc.reload().pin, newest)
		self.ok(self.agent(self.owner, "set_runtime", prototype=self.system.slug, version=older))
		self.assertEqual(self.doc.reload().pin, older)

		text = self.refused(self.agent(self.owner, "set_runtime", prototype=self.doc.slug, version=newest))
		self.assertIn("Change the design system's runtime", text)
		self.assertEqual(self.doc.reload().pin, older)

	def test_the_agent_is_not_told_to_upgrade_a_prototype_that_follows_a_system(self):
		reply = self.ok(self.agent(self.owner, "list_prototypes"))
		(row,) = [r for r in reply["structuredContent"]["prototypes"] if r["id"] == self.doc.name]
		self.assertIsNone(row["upgrade_to"])


class TestReaders(SystemCase):
	def test_the_page_renders_the_system_files(self):
		files = self.frame(self.doc)["files"]
		for path in OVERLAY:
			self.assertEqual(files[path], SYSTEM_FILES[path])
		self.assertNotIn("src/pages/Overview.vue", files)
		self.assertEqual(files["src/pages/Home.vue"], HOME)

	def test_the_system_wins_over_a_file_of_the_prototypes_own(self):
		utils.drop_prototype(self.doc.name)
		self.doc = utils.make_prototype(
			self.owner,
			"d2t-ds-proto",
			files={**FILES, "src/system/atoms/Button.vue": "<template>old</template>"},
		)
		use(self.doc, self.system.name)
		self.assertEqual(self.frame(self.doc)["files"]["src/system/atoms/Button.vue"], BUTTON)

	def test_the_agent_sees_them_marked_with_the_system(self):
		reply = self.ok(self.agent(self.owner, "list_files", prototype=self.doc.slug))
		rows = {row["path"]: row for row in reply["structuredContent"]["files"]}
		for path in OVERLAY:
			self.assertEqual(rows[path]["system"], self.address())
		self.assertNotIn("system", rows["src/pages/Home.vue"])
		self.assertIn("read-only", reply["content"][1]["text"])

		reply = self.ok(
			self.agent(
				self.owner,
				"read_files",
				prototype=self.doc.slug,
				paths=["src/system/atoms/Button.vue", "src/pages/Home.vue"],
			)
		)
		button, home = reply["structuredContent"]["files"]
		self.assertEqual((button["content"], button["system"]), (BUTTON, self.address()))
		self.assertNotIn("system", home)

	def test_a_note_can_pin_to_a_system_file(self):
		note = {
			"route": "/",
			"file": "src/system/atoms/Button.vue",
			"selector": ".sys-button",
			"title": "Too small",
			"fix": "Make it 32px",
		}
		self.ok(self.agent(self.owner, "add_notes", prototype=self.doc.slug, notes=[note]))

	def test_files_export_and_fork_take_them_as_plain_files(self):
		frappe.db.set_value("Sketch Prototype", self.doc.name, "is_public", 1)
		frappe.db.commit()
		with set_user(self.stranger):
			listed = api.list_prototype_files(self.doc.slug, "d2tdsown")
			self.assertEqual(sorted(r["path"] for r in listed), sorted([*FILES, *OVERLAY]))
			self.assertTrue(all(set(r) == {"path", "size"} for r in listed))
			read = api.read_prototype_file(self.doc.slug, "src/system/atoms/Button.vue", "d2tdsown")
			self.assertEqual(read["content"], BUTTON)

			api.export_prototype(self.doc.slug, "d2tdsown")
			names = zipfile.ZipFile(io.BytesIO(frappe.response["filecontent"])).namelist()
			self.assertEqual(sorted(names), sorted(f"{self.doc.slug}/{p}" for p in [*FILES, *OVERLAY]))

			row = api.fork_prototype("d2tdsown", self.doc.slug)
		self.addCleanup(utils.drop_prototype, row["name"])
		fork = frappe.get_doc("Sketch Prototype", row["name"])
		self.assertFalse(fork.system)
		self.assertEqual(
			prototype_files.read_tree(fork.name), {**FILES, **{p: SYSTEM_FILES[p] for p in OVERLAY}}
		)

	def test_the_card_counts_its_own_files_only(self):
		with set_user(self.owner):
			(row,) = [r for r in api.list_prototypes() if r["name"] == self.doc.name]
		self.assertEqual(row["file_count"], len(FILES))

	def test_check_errors_in_system_files_name_the_system(self):
		report = {
			"status": "errors",
			"errors": [
				{
					"kind": "compile",
					"file": "src/system/atoms/Button.vue",
					"line": 1,
					"column": 2,
					"message": "bad",
				},
				{"kind": "compile", "file": "src/pages/Home.vue", "line": 3, "column": 4, "message": "worse"},
			],
		}
		tools.tag_system_errors(self.doc, report)
		system, page = report["errors"]
		self.assertEqual(
			system["system"], {"name": self.system.title, "owner": "d2tdsown", "address": self.address()}
		)
		self.assertNotIn("system", page)
		text = tools.check_text(report)
		self.assertIn("in the design system d2t-ds-system by @d2tdsown; fix it there", text)
		self.assertIn("src/pages/Home.vue:3:4 worse\n", text + "\n")

	def test_the_merged_tree_counts_toward_the_files_cap(self):
		# 3 own files and 3 of the system's: a fourth file of its own makes 7.
		with patch.object(prototype_files, "MAX_TREE_FILES", 6):
			with self.assertRaisesRegex(frappe.ValidationError, "at most 6 files"):
				prototype_files.write_files(self.doc.name, [{"path": "src/pages/More.vue", "content": "x"}])


class TestRefusal(SystemCase):
	def assert_refused(self, reply):
		text = self.refused(reply)
		self.assertIn(f"belongs to the design system d2t-ds-system ({self.address()})", text)

	def test_every_agent_writer_is_refused_under_src_system(self):
		ref = self.doc.slug
		for tool, args in (
			("write_files", {"files": [{"path": "src/system/atoms/Button.vue", "content": "x"}]}),
			("write_files", {"files": [{"path": "./src//system/new.ts", "content": "x"}]}),
			("edit_file", {"path": "src/system/atoms/Button.vue", "old_string": "button", "new_string": "a"}),
			(
				"edit_files",
				{"edits": [{"path": "src/system/tokens.css", "old_string": "#0a7", "new_string": "#f00"}]},
			),
			("delete_file", {"path": "src/system/index.ts"}),
		):
			with self.subTest(tool=tool, args=args):
				self.assert_refused(self.agent(self.owner, tool, prototype=ref, **args))
		self.assertEqual(prototype_files.read_tree(self.system.name), SYSTEM_FILES)

	def test_a_move_into_src_system_is_refused(self):
		with (
			set_user(self.owner),
			self.assertRaisesRegex(frappe.ValidationError, "belongs to the design system"),
		):
			prototype_files.move_files(self.doc.name, {"src/pages/Home.vue": "src/system/Home.vue"})

	def test_make_default_is_refused_on_a_system_file(self):
		with (
			set_user(self.owner),
			self.assertRaisesRegex(frappe.ValidationError, "belongs to the design system"),
		):
			variant_default.set_default(self.doc, "src/system/atoms/Button.vue", "Size", "large")

	def test_a_restore_writes_src_system_only_once_the_system_is_gone(self):
		# A version from before the system held a src/system/ file of the prototype's own.
		# Restoring it takes the system off too (its row says none), so the file is the prototype's again.
		plain = utils.make_prototype(self.owner, "d2t-ds-restore", files={**FILES, "src/system/old.ts": "x"})
		self.addCleanup(utils.drop_prototype, plain.name)
		with set_user(self.owner):
			first = versions.record_created(plain, "First")
			prototype_files.delete_file(plain.name, "src/system/old.ts")
			versions.note(plain.name, "src/system/old.ts", versions.DELETED)
			versions.commit(plain, "Drop it")
		use(plain, self.system.name)
		with set_user(self.owner):
			versions.restore(plain.reload(), first.sequence)
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", plain.name, "system"))
		self.assertEqual(prototype_files.read_tree(plain.name)["src/system/old.ts"], "x")

	def test_an_invited_editors_variant_actions_are_refused_on_a_system(self):
		self.invite(self.system, self.mate)
		prototype_files.write_files(
			self.system.name, [{"path": "src/variants/@d2tdsmate/a.vue", "content": "<template/>"}]
		)
		with set_user(self.mate), self.assertRaises(frappe.PermissionError):
			viewer_api.delete_variant(self.system.name, option="@d2tdsmate/a")
		self.assertIn("src/variants/@d2tdsmate/a.vue", prototype_files.read_tree(self.system.name))


class TestRevision(SystemCase):
	def test_an_edit_to_the_system_moves_the_prototypes_revision(self):
		before = prototype_files.revision(self.doc.name)
		self.assertIn(":s3-", before)
		prototype_files.write_files(
			self.system.name, [{"path": "src/system/atoms/Button.vue", "content": BUTTON + "\n"}]
		)
		edited = prototype_files.revision(self.doc.name)
		self.assertNotEqual(edited, before)

		prototype_files.delete_file(self.system.name, "src/system/tokens.css")
		self.assertIn(":s2-", prototype_files.revision(self.doc.name))

	def test_the_systems_own_pages_do_not_move_it(self):
		before = prototype_files.revision(self.doc.name)
		prototype_files.write_files(
			self.system.name, [{"path": "src/pages/Overview.vue", "content": "<template/>"}]
		)
		self.assertEqual(prototype_files.revision(self.doc.name), before)

	def test_the_card_goes_stale_and_every_prototype_that_uses_it_is_refreshed(self):
		with patch.object(thumbnails, "request_one") as one:
			thumbnails.request_refresh(self.system.name)
		self.assertEqual([c.args[0] for c in one.call_args_list], [self.system.name, self.doc.name])

		with patch.object(thumbnails, "request_one") as one:
			thumbnails.request_refresh(self.doc.name)
		self.assertEqual([c.args[0] for c in one.call_args_list], [self.doc.name])


class TestRendered(SystemCase):
	"""The page in a real browser (`check`): the system's Button renders, and its errors name the system."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()
		utils.require_checkd()

	def check(self) -> dict:
		frappe.db.commit()
		reply = self.ok(self.agent(self.owner, "check", prototype=self.doc.slug))
		return reply

	def test_the_page_imports_the_system_and_a_broken_atom_names_the_system(self):
		reply = self.check()
		self.assertEqual(reply["structuredContent"]["status"], "ok", reply["content"][0]["text"])

		prototype_files.write_files(
			self.system.name,
			[{"path": "src/system/atoms/Button.vue", "content": "<template><button>{{ </button></template>"}],
		)
		reply = self.check()
		errors = reply["structuredContent"]["errors"]
		self.assertTrue(errors, reply["content"][0]["text"])
		self.assertEqual(errors[0]["file"], "src/system/atoms/Button.vue")
		self.assertEqual(errors[0]["system"]["owner"], "d2tdsown")
		self.assertIn("fix it there", reply["content"][0]["text"])


class TestNoSystem(IntegrationTestCase):
	"""A Prototype with no system is exactly as before."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.owner = utils.make_user("dsnone", "d2tdsnone")
		cls.addClassCleanup(utils.drop_user, cls.owner)

	def test_it_reads_writes_and_stamps_as_before(self):
		doc = utils.make_prototype(self.owner, "d2t-ds-none", files={**FILES, "src/system/mine.ts": "x"})
		self.addCleanup(utils.drop_prototype, doc.name)
		self.assertEqual(doc.kind, prototype.KIND_PROTOTYPE)
		self.assertEqual(prototype_files.overlay(doc.name), {})
		self.assertEqual(
			prototype_files.list_files(doc.name, overlaid=True), prototype_files.list_files(doc.name)
		)
		self.assertEqual(
			prototype_files.read_tree(doc.name, overlaid=True), prototype_files.read_tree(doc.name)
		)
		self.assertNotIn(":s", prototype_files.revision(doc.name))
		with set_user(self.owner):
			prototype_files.write_files(doc.name, [{"path": "src/system/mine.ts", "content": "y"}])
			prototype_files.delete_file(doc.name, "src/system/mine.ts")
