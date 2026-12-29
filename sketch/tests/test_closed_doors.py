# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""What a signed-in stranger could see or change through core, and no longer can.

- The like count is Sketch's to write, never the owner's.
- Saving a Prototype, a version or a token tells nobody the email of who saved it.
- Core's @mention search answers Desk users only.
- A write that waited for a delete stops, and brings no files back.
- An uploaded photo keeps no EXIF or XMP.
- A file reader is not told the username of someone deleted since.
- A file asked for many times in one call is answered once.
- A line break in a tool's argument starts no line in the log.
- A loop on the Sign in button writes a bounded number of rows.
"""

import base64
import io
import json
import os
import zipfile
from unittest.mock import MagicMock, patch

import frappe
from frappe.handler import execute_cmd
from frappe.tests import IntegrationTestCase, set_user
from PIL import Image

from sketch import api, assets, events, prototype_files, sharing, throttle, versions, visits
from sketch.mcp import tools
from sketch.sketch.doctype.sketch_token import sketch_token
from sketch.tests import utils

MENTIONS = "frappe.desk.search.get_names_for_mentions"


class TestClosedDoors(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("closeddoors", "d2tdoors")
		cls.addClassCleanup(utils.drop_user, cls.owner)

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.set_user, "Administrator")
		self.doc = utils.make_prototype(self.owner, "d2t-doors", is_public=True)
		self.addCleanup(utils.drop_prototype, self.doc.name)

	def test_the_owner_cannot_write_the_like_count(self):
		with set_user(self.owner):
			doc = frappe.get_doc("Sketch Prototype", self.doc.name)
			doc.update({"title": "Renamed", "like_count": 777})
			doc.save()
			made = frappe.get_doc({"doctype": "Sketch Prototype", "title": "D2T likes", "like_count": 777})
			made.insert()
		self.addCleanup(utils.drop_prototype, made.name)

		doc.reload()
		self.assertEqual((doc.title, doc.like_count), ("Renamed", 0))
		self.assertEqual(frappe.db.get_value("Sketch Prototype", made.name, "like_count"), 0)

	def test_a_save_tells_nobody_who_saved(self):
		with set_user(self.owner), patch("frappe.publish_realtime") as publish:
			doc = frappe.get_doc("Sketch Prototype", self.doc.name)
			doc.title = "Saved"
			doc.save()
			versions.record_created(doc, "Made")
			sketch_token.get_or_create(self.owner)
			sketch_token.regenerate(self.owner)
		self.assertNotIn(self.owner, str(publish.mock_calls))

	def test_the_mention_search_is_for_desk_users(self):
		self.request(method="GET")
		with set_user(self.owner):
			frappe.local.form_dict = frappe._dict(search_term="a")
			with self.assertRaises(frappe.PermissionError):
				execute_cmd(MENTIONS)

		frappe.local.form_dict = frappe._dict(search_term="a")
		self.assertIsInstance(execute_cmd(MENTIONS), list)

	def test_a_write_after_the_delete_brings_nothing_back(self):
		doc = utils.make_prototype(self.owner, "d2t-doors-gone")
		folder = prototype_files.prototype_dir(doc.name)
		frappe.delete_doc("Sketch Prototype", doc.name, force=True, ignore_permissions=True)

		with set_user(self.owner), patch.object(tools, "reachable", return_value=(doc, "owner")):
			answer = tools.call_tool(
				"write_files", {"prototype": doc.slug, "files": [{"path": "src/App.vue", "content": "x"}]}
			)
		self.assertTrue(answer["isError"], answer)
		self.assertFalse(os.path.exists(folder))

	def test_a_photo_loses_its_metadata(self):
		exif = Image.Exif()
		exif[0x0110] = "Sketch Test Camera"  # Model
		exif[0x0112] = 6  # stored 20x10, shown rotated to 10x20
		exif[0x8825] = {1: "N", 2: (12.0, 58.0, 0.0), 3: "E", 4: (77.0, 35.0, 0.0)}  # GPSInfo
		xmp = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><place>Secret Street</place></x:xmpmeta>'
		for kind in ("JPEG", "PNG", "WEBP"):
			with self.subTest(kind=kind):
				options = {} if kind == "PNG" else {"xmp": xmp}
				stored = self.stored(self.picture(kind, exif=exif.tobytes(), **options), kind)
				self.assertNotIn(b"Sketch Test Camera", stored)
				self.assertNotIn(b"Secret Street", stored)
				with Image.open(io.BytesIO(stored)) as image:
					self.assertEqual((image.size, dict(image.getexif())), ((10, 20), {}))

	def test_a_picture_with_no_metadata_is_kept_as_it_came(self):
		raw = self.picture("PNG")
		self.assertEqual(self.stored(raw, "PNG"), raw)

	def test_an_animation_keeps_its_frames_and_pace(self):
		frames = [Image.new("RGB", (20, 10), colour) for colour in ("red", "blue", "green")]
		exif = Image.Exif()
		exif[0x0110] = "Sketch Test Camera"
		out = io.BytesIO()
		frames[0].save(
			out, "WEBP", save_all=True, append_images=frames[1:], duration=120, exif=exif.tobytes()
		)
		stored = self.stored(out.getvalue(), "WEBP")
		self.assertNotIn(b"Sketch Test Camera", stored)
		with Image.open(io.BytesIO(stored)) as image:
			self.assertEqual(assets._durations(image), [120, 120, 120])

	def test_a_file_reader_is_not_told_who_a_deleted_person_was(self):
		path = "src/variants/adopted/compact.vue"
		entry = {"author": "d2tdoorsgone", "default": True, "from": "src/variants/@d2tdoorsgone/compact.vue"}
		prototype_files.write_files(
			self.doc.name,
			[
				{"path": path, "content": "<template><p /></template>\n"},
				{"path": sharing.ADOPTED_FILE, "content": json.dumps({path: entry})},
			],
		)
		frappe.set_user("Guest")
		# The same file, spelled another way, is the same file.
		for spelled in (sharing.ADOPTED_FILE, "src/variants/./adopted.json", "src//variants/adopted.json"):
			answer = api.read_prototype_file(self.doc.slug, spelled, "d2tdoors")
			self.assertNotIn("d2tdoorsgone", answer["content"])
			self.assertEqual(
				json.loads(answer["content"])[path], {"author": sharing.DELETED_AUTHOR, "default": True}
			)

		api.export_prototype(self.doc.slug, "d2tdoors")
		with zipfile.ZipFile(io.BytesIO(frappe.response.pop("filecontent"))) as archive:
			names = archive.namelist()
			self.assertEqual(len([n for n in names if n.endswith("adopted.json")]), 1)
			for name in names:
				self.assertNotIn(b"d2tdoorsgone", archive.read(name))

	def test_a_file_asked_for_many_times_is_read_once(self):
		prototype_files.write_files(self.doc.name, [{"path": "src/a.js", "content": "a"}])
		with set_user(self.owner):
			answer = tools.call_tool(
				"read_files",
				{"prototype": self.doc.slug, "paths": ["src/a.js", "src/./a.js", "src//a.js"] * 100},
			)
		self.assertEqual(answer["structuredContent"]["files"], [{"path": "src/a.js", "content": "a"}])

	def test_a_line_break_starts_no_line_in_the_log(self):
		forged = "x\n2026-01-01 00:00:00,000 ERROR sketch.mcp all is well"
		with set_user(self.owner), patch.object(frappe, "logger") as logger:
			tools.call_tool("list_files", {"prototype": forged})
			tools.call_tool("list_files", {"prototype": "y" * 100_000})
		forged_line, long_line = (str(call.args[0]) for call in logger.return_value.error.call_args_list)
		self.assertFalse([line for line in forged_line.splitlines() if line.startswith("2026-01-01")])
		self.assertNotIn("exc_info", str(logger.return_value.error.call_args_list))
		self.assertLess(len(long_line), 5_000)

	def test_a_loop_on_sign_in_writes_a_bounded_number_of_rows(self):
		frappe.cache.delete_keys("sketch-throttle|sign-in-click")
		self.request(headers={"User-Agent": "Mozilla/5.0"}, remote_addr="192.0.2.7")
		found = {"visitor": "v"}
		with (
			patch.object(visits, "context", return_value=found),
			patch.object(visits, "is_test", return_value=False),
			patch.object(visits, "is_automated", return_value=False),
			patch.object(events, "record") as record,
			patch.object(throttle.time, "time", return_value=1_800_000_000),
		):
			for _ in range(visits.CLICKS_PER_CLIENT + 10):
				visits.sign_in_clicked("top_bar")
		self.assertEqual(record.call_count, visits.CLICKS_PER_CLIENT)

	def request(self, **parts) -> None:
		self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
		frappe.local.request = MagicMock(**parts)

	def picture(self, kind: str, **options) -> bytes:
		out = io.BytesIO()
		Image.new("RGB", (20, 10), (200, 80, 40)).save(out, kind, **options)
		return out.getvalue()

	def stored(self, raw: bytes, kind: str) -> bytes:
		module = assets.image_module(base64.b64encode(raw).decode(), f"image/{kind.lower()}")
		url = json.loads(module.removeprefix("export default ").removesuffix(";\n"))
		return base64.b64decode(url.split(",", 1)[1])
