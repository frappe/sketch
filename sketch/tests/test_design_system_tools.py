# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Design systems, the doors: versions, the agent's tools, the web API and delete.

The rules this file holds:

- A version keeps the design system its Prototype used, and a restore links it again,
  refused when that system was deleted or is no longer shared.
- `set_system` (agent) and `api.set_system` (page) switch the link as one version with
  the files unchanged; the Pin follows; own src/system/ files refuse the switch.
- `list_systems` lists your own and the shared ones, with how many prototypes use each.
- `create_system` makes an empty system or a copy; `create_prototype` takes `system`.
- Every file tool works on a system by its slug for its owner; `set_public` stays refused.
- A system that prototypes use cannot be deleted, and the refusal says how many and whose.
"""

import json
from unittest.mock import patch

import frappe
from frappe.tests import set_user

from sketch import api, prototype, prototype_files, systems, versions
from sketch.tests import utils
from sketch.tests.test_design_systems import FILES, SYSTEM_FILES, SystemCase, make_system, use

VERSION = "Sketch Prototype Version"


def versions_of(name: str) -> list[dict]:
	return frappe.get_all(
		VERSION,
		filters={"prototype": name},
		fields=["sequence", "kind", "prompt", "changes", "manifest", "system"],
		order_by="sequence asc",
	)


class TestVersions(SystemCase):
	def first(self, doc):
		with set_user(doc.owner):
			version = versions.record_created(doc.reload(), "First")
		frappe.db.commit()
		return version

	def test_a_version_keeps_the_system_it_was_made_with(self):
		plain = utils.make_prototype(self.owner, "d2t-ds-plainv", files=FILES)
		self.addCleanup(utils.drop_prototype, plain.name)
		self.assertEqual(self.first(self.doc).system, self.system.name)
		self.assertEqual(self.first(plain).system, "")

	def test_a_restore_links_the_system_again(self):
		first = self.first(self.doc)
		with set_user(self.owner):
			systems.switch(self.doc.reload(), None, source="Agent")
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"))

		reply = self.ok(
			self.agent(self.owner, "restore_version", prototype=self.doc.slug, sequence=first.sequence)
		)
		result = reply["structuredContent"]
		self.assertTrue(result["recorded"])
		self.assertEqual(result["system"], {"before": None, "after": "d2t-ds-system"})
		self.assertIn("switched the design system from none to d2t-ds-system", reply["content"][0]["text"])
		self.assertEqual(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"), self.system.name)
		self.assertEqual(versions_of(self.doc.name)[-1].system, self.system.name)

	def test_a_dry_run_says_the_system_would_change_and_changes_nothing(self):
		first = self.first(self.doc)
		with set_user(self.owner):
			systems.switch(self.doc.reload(), None, source="Agent")
		reply = self.ok(
			self.agent(
				self.owner, "restore_version", prototype=self.doc.slug, sequence=first.sequence, dry_run=True
			)
		)
		self.assertEqual(reply["structuredContent"]["system"], {"before": None, "after": "d2t-ds-system"})
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"))

	def test_a_deleted_system_is_refused(self):
		first = self.first(self.doc)
		with set_user(self.owner):
			systems.switch(self.doc.reload(), None, source="Agent")
		utils.drop_prototype(self.system.name)
		text = self.refused(
			self.agent(self.owner, "restore_version", prototype=self.doc.slug, sequence=first.sequence)
		)
		self.assertIn(f"Version {first.sequence} used a design system that has been deleted since", text)

	def test_a_system_no_longer_shared_is_refused(self):
		self.invite(self.system, self.mate)
		theirs = utils.make_prototype(self.mate, "d2t-ds-theirsv", files=FILES)
		self.addCleanup(utils.drop_prototype, theirs.name)
		use(theirs, self.system.name)
		first = self.first(theirs)
		with set_user(self.mate):
			systems.switch(theirs.reload(), None, source="Agent")
		with set_user(self.owner):
			api.remove_editor(self.system.slug, "d2tdsmate")
		frappe.db.commit()

		text = self.refused(
			self.agent(self.mate, "restore_version", prototype=theirs.slug, sequence=first.sequence)
		)
		self.assertIn("used the design system d2t-ds-system, which is no longer shared with you", text)
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", theirs.name, "system"))


class TestSetSystem(SystemCase):
	def other_system(self, pin: str | None = None):
		other = make_system(self.owner, "d2t-ds-two")
		self.addCleanup(utils.drop_prototype, other.name)
		if pin:
			frappe.db.set_value("Sketch Prototype", other.name, "pin", pin)
			frappe.db.commit()
		return other

	def test_the_agent_switches_as_one_version_with_the_files_unchanged(self):
		pins = prototype.available_pins()
		other = self.other_system(pins[-1] if len(pins) > 1 else None)
		before = prototype_files.read_tree(self.doc.name)
		reply = self.ok(self.agent(self.owner, "set_system", prototype=self.doc.slug, system=other.slug))

		self.assertEqual(reply["structuredContent"]["system"], f"d2tdsown/{other.slug}")
		self.assertIn("Design system: d2t-ds-system → d2t-ds-two", reply["content"][0]["text"])
		self.assertEqual(prototype_files.read_tree(self.doc.name), before)
		(version,) = versions_of(self.doc.name)
		self.assertEqual(version.prompt, "Design system: d2t-ds-system → d2t-ds-two")
		self.assertEqual(json.loads(version.changes), [])
		self.assertEqual(version.system, other.name)
		# The Pin moves with the system.
		self.assertEqual(
			frappe.db.get_value("Sketch Prototype", self.doc.name, "pin"),
			frappe.db.get_value("Sketch Prototype", other.name, "pin"),
		)

	def test_restoring_the_version_before_switches_back(self):
		with set_user(self.owner):
			first = versions.record_created(self.doc.reload(), "First")
		other = self.other_system()
		self.ok(self.agent(self.owner, "set_system", prototype=self.doc.slug, system=other.slug))
		self.ok(self.agent(self.owner, "restore_version", prototype=self.doc.slug, sequence=first.sequence))
		self.assertEqual(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"), self.system.name)

	def test_an_empty_system_removes_the_link(self):
		reply = self.ok(self.agent(self.owner, "set_system", prototype=self.doc.slug, system=""))
		self.assertIsNone(reply["structuredContent"]["system"])
		self.assertEqual(versions_of(self.doc.name)[-1].prompt, "Design system: d2t-ds-system → none")

	def test_the_same_system_changes_nothing(self):
		reply = self.ok(
			self.agent(self.owner, "set_system", prototype=self.doc.slug, system=self.system.slug)
		)
		self.assertIn("Nothing changed", reply["content"][0]["text"])
		self.assertEqual(versions_of(self.doc.name), [])

	def test_own_src_system_files_refuse_the_switch_and_say_what_to_move(self):
		plain = utils.make_prototype(
			self.owner, "d2t-ds-ownsys", files={**FILES, "src/system/Card.vue": "<template/>"}
		)
		self.addCleanup(utils.drop_prototype, plain.name)
		text = self.refused(
			self.agent(self.owner, "set_system", prototype=plain.slug, system=self.system.slug)
		)
		self.assertIn("own files under src/system/ (src/system/Card.vue)", text)
		self.assertIn("Move them", text)
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", plain.name, "system"))

	def test_pending_work_is_kept_as_its_own_version_first(self):
		self.ok(
			self.agent(
				self.owner,
				"write_files",
				prototype=self.doc.slug,
				files=[{"path": "src/pages/About.vue", "content": "<template/>"}],
			)
		)
		self.ok(self.agent(self.owner, "set_system", prototype=self.doc.slug, system=""))
		prompts = [row.prompt for row in versions_of(self.doc.name)]
		self.assertEqual(
			prompts,
			[
				"Unsaved changes, kept before changing the design system",
				"Design system: d2t-ds-system → none",
			],
		)

	def test_only_the_owner_and_only_a_system_they_can_use(self):
		self.invite(self.doc, self.mate)
		self.refused(self.agent(self.mate, "set_system", prototype=f"d2tdsown/{self.doc.slug}", system=""))

		theirs = make_system(self.stranger, "d2t-ds-strsys")
		self.addCleanup(utils.drop_prototype, theirs.name)
		self.refused(
			self.agent(self.owner, "set_system", prototype=self.doc.slug, system=f"d2tdsstr/{theirs.slug}")
		)
		plain = utils.make_prototype(self.owner, "d2t-ds-notsys")
		self.addCleanup(utils.drop_prototype, plain.name)
		text = self.refused(self.agent(self.owner, "set_system", prototype=self.doc.slug, system=plain.slug))
		self.assertIn("is a prototype, not a design system", text)
		self.assertEqual(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"), self.system.name)

	def test_a_system_never_uses_one(self):
		other = self.other_system()
		text = self.refused(
			self.agent(self.owner, "set_system", prototype=other.slug, system=self.system.slug)
		)
		self.assertIn("cannot use another design system", text)

	def test_the_page_switches_by_id(self):
		other = self.other_system()
		with set_user(self.owner):
			row = api.set_system(self.doc.slug, other.name)
			self.assertEqual(row["system"], other.name)
			self.assertEqual(row["name"], self.doc.name)
			self.assertIsNone(api.set_system(self.doc.slug, "")["system"])

		theirs = make_system(self.stranger, "d2t-ds-strweb")
		self.addCleanup(utils.drop_prototype, theirs.name)
		with set_user(self.owner), self.assertRaises(frappe.DoesNotExistError):
			api.set_system(self.doc.slug, theirs.name)
		self.assertEqual(versions_of(self.doc.name)[-1].kind, versions.REQUEST)


class TestListSystems(SystemCase):
	def setUp(self):
		super().setUp()
		self.invite(self.system, self.mate)
		self.theirs = utils.make_prototype(self.mate, "d2t-ds-matep", files=FILES)
		self.addCleanup(utils.drop_prototype, self.theirs.name)
		use(self.theirs, self.system.name)

	def listed(self, user) -> list[dict]:
		return self.ok(self.agent(user, "list_systems"))["structuredContent"]["systems"]

	def test_the_owner_sees_their_own_and_who_uses_it(self):
		(row,) = [row for row in self.listed(self.owner) if row["id"] == self.system.name]
		self.assertEqual(row["slug"], self.system.slug)
		self.assertEqual(row["name"], "d2t-ds-system")
		self.assertEqual(row["owner"]["username"], "d2tdsown")
		self.assertEqual(row["pin"], self.system.pin)
		self.assertEqual(row["used_by"], {"mine": 1, "others": 1})
		self.assertTrue(row["can_edit"])

	def test_someone_it_is_shared_with_sees_it_by_its_address(self):
		(row,) = self.listed(self.mate)
		self.assertEqual(row["slug"], self.address())
		self.assertEqual(row["used_by"], {"mine": 1, "others": 1})
		self.assertFalse(row["can_edit"])
		self.assertEqual(self.listed(self.stranger), [])

	def test_the_page_gets_the_same_and_the_picture(self):
		with set_user(self.mate):
			(row,) = api.list_systems()
		self.assertEqual(row["name"], self.system.name)
		self.assertEqual(row["address"], self.address())
		self.assertEqual(row["used_by"], {"mine": 1, "others": 1})
		self.assertFalse(row["can_edit"])
		self.assertIn("thumbnail", row)
		self.assertEqual(row["owner"]["username"], "d2tdsown")

	def test_prototypes_are_never_listed(self):
		ids = {row["id"] for row in self.listed(self.owner)}
		self.assertNotIn(self.doc.name, ids)


class TestCreate(SystemCase):
	def test_an_empty_system(self):
		reply = self.ok(self.agent(self.owner, "create_system", name="d2t-ds-empty"))
		record = reply["structuredContent"]
		self.addCleanup(utils.drop_prototype, record["id"])
		self.assertEqual(record["kind"], "system")
		self.assertEqual(frappe.db.get_value("Sketch Prototype", record["id"], "kind"), prototype.KIND_SYSTEM)
		self.assertEqual(prototype_files.read_tree(record["id"]), {})

	def test_a_copy_of_a_shared_system_takes_its_whole_tree(self):
		self.invite(self.system, self.mate)
		reply = self.ok(
			self.agent(self.mate, "create_system", name="d2t-ds-copy", **{"from": self.address()})
		)
		record = reply["structuredContent"]
		self.addCleanup(utils.drop_prototype, record["id"])
		self.assertEqual(prototype_files.read_tree(record["id"]), SYSTEM_FILES)
		self.assertEqual(record["pin"], self.system.pin)
		(version,) = versions_of(record["id"])
		self.assertEqual(version.prompt, f"Copied from the design system {self.address()}")

	def test_a_copy_needs_a_system_you_can_reach(self):
		self.refused(
			self.agent(self.stranger, "create_system", name="d2t-ds-nope", **{"from": self.address()})
		)
		self.refused(self.agent(self.owner, "create_system", name="d2t-ds-nope", **{"from": self.doc.slug}))
		self.assertFalse(frappe.db.exists("Sketch Prototype", {"title": "d2t-ds-nope"}))

	def test_it_counts_toward_the_cap(self):
		with patch.object(prototype, "MAX_PROTOTYPES_PER_USER", 2):
			text = self.refused(self.agent(self.owner, "create_system", name="d2t-ds-over"))
		self.assertIn("limit of 2", text)

	def test_a_prototype_made_on_a_system(self):
		self.invite(self.system, self.mate)
		reply = self.ok(self.agent(self.mate, "create_prototype", name="d2t-ds-onsys", system=self.address()))
		record = reply["structuredContent"]
		self.addCleanup(utils.drop_prototype, record["id"])
		self.assertEqual(record["system"], self.address())
		self.assertEqual(record["kind"], "prototype")
		self.assertEqual(record["pin"], self.system.pin)
		self.assertIsNone(record["upgrade_to"])

		self.refused(
			self.agent(self.stranger, "create_prototype", name="d2t-ds-nosys", system=self.address())
		)
		self.assertFalse(frappe.db.exists("Sketch Prototype", {"title": "d2t-ds-nosys"}))


class TestFileToolsOnASystem(SystemCase):
	def test_its_owner_works_on_it_by_its_slug(self):
		slug = self.system.slug
		self.ok(
			self.agent(
				self.owner,
				"write_files",
				prototype=slug,
				files=[{"path": "src/system/atoms/Badge.vue", "content": "<template><b/></template>"}],
			)
		)
		self.ok(
			self.agent(
				self.owner,
				"edit_files",
				prototype=slug,
				edits=[{"path": "src/system/tokens.css", "old_string": "#0a7", "new_string": "#05a"}],
			)
		)
		self.ok(self.agent(self.owner, "delete_file", prototype=slug, path="src/system/atoms/Badge.vue"))
		paths = [
			row["path"]
			for row in self.ok(self.agent(self.owner, "list_files", prototype=slug))["structuredContent"][
				"files"
			]
		]
		self.assertIn("src/system/tokens.css", paths)
		read = self.ok(self.agent(self.owner, "read_files", prototype=slug, paths=["src/system/tokens.css"]))
		self.assertIn("#05a", read["structuredContent"]["files"][0]["content"])

		self.ok(self.agent(self.owner, "commit", prototype=slug, prompt="Blue accent"))
		history = self.ok(self.agent(self.owner, "list_versions", prototype=slug))["structuredContent"][
			"versions"
		]
		self.assertEqual(history[0]["prompt"], "Blue accent")
		self.ok(
			self.agent(
				self.owner,
				"edit_file",
				prototype=slug,
				path="src/system/tokens.css",
				old_string="#05a",
				new_string="#a00",
			)
		)
		self.ok(self.agent(self.owner, "commit", prototype=slug, prompt="Red accent"))
		self.ok(self.agent(self.owner, "restore_version", prototype=slug, sequence=history[0]["sequence"]))
		self.assertIn("#05a", prototype_files.read_tree(self.system.name)["src/system/tokens.css"])

		renamed = self.ok(self.agent(self.owner, "set_name", prototype=slug, name="Acme"))
		self.assertEqual(json.loads(renamed["content"][0]["text"])["title"], "Acme")
		self.refused(self.agent(self.owner, "set_public", prototype=slug, is_public=True))


class TestCheckASystem(SystemCase):
	"""`check` opens a design system by its slug, on its own pages, in a real browser."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()
		utils.require_checkd()

	def test_it_renders(self):
		reply = self.ok(self.agent(self.owner, "check", prototype=self.system.slug))
		self.assertEqual(reply["structuredContent"]["status"], "ok", reply["content"][0]["text"])


class TestDelete(SystemCase):
	def test_the_message_counts_and_says_whose(self):
		cases = {
			(1, 0): "Used in 1 prototype. Switch it to another design system first.",
			(1, 1): "Used in 1 prototype, someone else's. Switch it to another design system first.",
			(2, 0): "Used in 2 prototypes. Switch them to another design system first.",
			(
				2,
				2,
			): "Used in 2 prototypes, all of them other people's. Switch them to another design system first.",
			(
				3,
				1,
			): "Used in 3 prototypes, 1 of them someone else's. Switch them to another design system first.",
			(
				6,
				2,
			): "Used in 6 prototypes, 2 of them other people's. Switch them to another design system first.",
		}
		for (total, others), message in cases.items():
			self.assertEqual(systems.in_use_message(total, others), message)

	def test_a_system_in_use_is_not_deleted_and_the_page_can_list_yours(self):
		self.invite(self.system, self.mate)
		theirs = utils.make_prototype(self.mate, "d2t-ds-matedel", files=FILES)
		self.addCleanup(utils.drop_prototype, theirs.name)
		use(theirs, self.system.name)

		with set_user(self.owner):
			with self.assertRaisesRegex(
				frappe.ValidationError, "Used in 2 prototypes, 1 of them someone else's"
			):
				api.delete_prototype(self.system.slug)
			used = api.system_users(self.system.slug)
		self.assertTrue(frappe.db.exists("Sketch Prototype", self.system.name))
		self.assertEqual((used["total"], used["mine"], used["others"]), (2, 1, 1))
		self.assertEqual([row["name"] for row in used["prototypes"]], [self.doc.name])

	def test_an_unused_system_is_deleted(self):
		use(self.doc, None)
		with set_user(self.owner):
			api.delete_prototype(self.system.slug)
		self.assertFalse(frappe.db.exists("Sketch Prototype", self.system.name))

	def test_a_forced_delete_lets_its_prototypes_go(self):
		# Its owner's account going deletes it by force; the prototypes that used it keep their files.
		utils.drop_prototype(self.system.name)
		self.assertIsNone(frappe.db.get_value("Sketch Prototype", self.doc.name, "system"))
		self.assertEqual(prototype_files.read_tree(self.doc.name), FILES)
