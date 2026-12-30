# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""No file that leaves Sketch names someone who is gone (`sketch.outgoing`).

The owner adopted a variant from a person whose account was then deleted, or disabled. The registry on disk
still names them, for undo and restore. Every way a file reaches a reader is asked for it here.
"""

import io
import json
import zipfile

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import api, prototype_files, sharing
from sketch.mcp import tools
from sketch.tests import utils
from sketch.viewer import SketchViewerRenderer

GONE = "d2toutgone"
ADOPTED = "src/variants/adopted/compact.vue"
VARIANT = "<template><p>compact</p></template>\n"


class TestOutgoing(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		self.owner = self.person("outowner", "d2toutowner")
		self.reader = self.person("outreader", "d2toutreader")
		self.editor = self.person("outeditor", "d2touteditor")
		self.gone = self.person("outgone", GONE)
		self.registry = {
			ADOPTED: {
				"author": GONE,
				"default": True,
				"at": str(frappe.utils.now()),
				"from": f"src/variants/@{GONE}/compact.vue",
			}
		}
		self.doc = utils.make_prototype(
			self.owner,
			"d2t-outgoing",
			files={ADOPTED: VARIANT, sharing.ADOPTED_FILE: json.dumps(self.registry)},
			is_public=True,
		)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		frappe.get_doc(
			{"doctype": "Sketch Prototype Editor", "prototype": self.doc.name, "user": self.editor}
		).insert(ignore_permissions=True)

	def person(self, suffix: str, username: str) -> str:
		user = utils.make_user(suffix, username)
		self.addCleanup(utils.drop_user, user)
		self.addCleanup(frappe.set_user, "Administrator")
		return user

	def delete(self) -> None:
		frappe.delete_doc("User", self.gone, ignore_permissions=True)

	def disable(self) -> None:
		frappe.db.set_value("User", self.gone, "enabled", 0)

	def everything_sent(self) -> dict[str, str]:
		"""{the way out: the registry as it leaves}, for every way out there is."""
		sent = {}
		with set_user("Guest"):
			# The same file, spelled another way, is the same file.
			for path in (sharing.ADOPTED_FILE, "src/variants/./adopted.json", "src//variants/adopted.json"):
				sent[path] = api.read_prototype_file(self.doc.slug, path, "d2toutowner")["content"]

			api.export_prototype(self.doc.slug, "d2toutowner")
			with zipfile.ZipFile(io.BytesIO(frappe.response.pop("filecontent"))) as archive:
				(entry,) = [name for name in archive.namelist() if name.endswith("adopted.json")]
				sent["zip"] = archive.read(entry).decode()

			renderer = SketchViewerRenderer(path=f"u/d2toutowner/{self.doc.slug}")
			self.assertTrue(renderer.can_render())
			self.page = renderer.frame_payload()
			sent["viewer"] = self.page["files"][sharing.ADOPTED_FILE]

		for user, prototype in ((self.owner, self.doc.slug), (self.editor, f"d2toutowner/{self.doc.slug}")):
			sent[f"agent of {user}"] = self.agent_reads(user, prototype)

		with set_user(self.reader):
			fork = api.fork_prototype("d2toutowner", self.doc.slug)
			self.addCleanup(utils.drop_prototype, fork["name"])
		sent["fork on disk"] = prototype_files.read_tree(fork["name"])[sharing.ADOPTED_FILE]
		return sent

	def agent_reads(self, user: str, prototype: str) -> str:
		with set_user(user):
			answer = tools.call_tool(
				"read_files", {"prototype": prototype, "paths": ["src/variants/./adopted.json"]}
			)
		self.assertFalse(answer.get("isError"), answer)
		return answer["structuredContent"]["files"][0]["content"]

	def assert_nobody_named(self, expected: dict) -> None:
		for way, content in self.everything_sent().items():
			with self.subTest(way=way):
				self.assertNotIn(GONE, content)
				self.assertEqual(json.loads(content), {ADOPTED: expected})
		on_disk = prototype_files.read_tree(self.doc.name)[sharing.ADOPTED_FILE]
		self.assertEqual(json.loads(on_disk), self.registry, "undo and restore need it")

	def test_a_deleted_person_is_not_named(self):
		self.delete()
		kept = {key: self.registry[ADOPTED][key] for key in ("default", "at")}
		self.assert_nobody_named({"author": sharing.DELETED_AUTHOR, **kept})
		self.assertIn(sharing.DELETED_AUTHOR, self.page["authors"])

	def test_a_disabled_person_is_not_named(self):
		"""And the page still leaves their adopted variant out, with no author to show for it."""
		self.disable()
		self.assert_nobody_named({key: self.registry[ADOPTED][key] for key in ("default", "at")})
		self.assertEqual(self.page["authors"], {})

	def test_a_person_who_is_here_is_named(self):
		stored = json.dumps(self.registry)
		self.assertEqual(set(self.everything_sent().values()), {stored})

	def test_a_registry_of_odd_shape_leaves_as_it_is(self):
		odd = json.dumps({"a": 1, "b": {"author": ["x"]}, "c": {"author": None}})
		prototype_files.write_files(self.doc.name, [{"path": sharing.ADOPTED_FILE, "content": odd}])
		self.assertEqual(set(self.everything_sent().values()), {odd})
