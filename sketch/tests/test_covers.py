# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The card cover: an uploaded image or a page, in place of the picture of `/`.

`TestCoverStore` is the disk and the precedence, with no browser and no server.
`TestCoverApi` is the SPA's two methods and who may call them.
`TestCoverDoor` is `/t/...` serving the upload, and the link preview using it.
`TestSetCoverTool` is the MCP tool.
`TestCoverCapture` takes a cover page in a real browser. It needs checkd and a Runtime.
"""

import base64
import hashlib
import io
import json
import os
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, set_user
from PIL import Image

from sketch import api, covers, prototype_files, thumbnails
from sketch.mcp import tools
from sketch.patches.v1_0 import recapture_cards_of_the_landing_page
from sketch.tests import utils
from sketch.tests.test_thumbnails import MOUNTING_TREE, TREE, shot
from sketch.viewer import SketchViewerRenderer


def picture(fmt: str = "PNG", size=(64, 40), color=(200, 30, 30), **options) -> bytes:
	out = io.BytesIO()
	Image.new("RGB", size, color).save(out, fmt, **options)
	return out.getvalue()


def digest(data: bytes | None) -> str:
	return hashlib.sha256(data or b"").hexdigest()


COVER_TREE = {
	**MOUNTING_TREE,
	"src/pages/Cover.vue": (
		"<template>\n  <div class='flex h-screen items-center justify-center bg-surface-gray-9'>\n"
		"    <h1 class='text-3xl-semibold text-ink-white'>Cover</h1>\n  </div>\n</template>\n"
	),
	"src/router.ts": (
		"import type { RouteRecordRaw } from 'vue-router'\n"
		"import Home from './pages/Home.vue'\n"
		"import Cover from './pages/Cover.vue'\n\n"
		"const routes: RouteRecordRaw[] = [\n"
		"  { path: '/', name: 'Home', component: Home },\n"
		"  { path: '/cover', name: 'Cover', component: Cover },\n"
		"  { path: '/users/:id', name: 'User', component: Home },\n"
		"]\n\nexport default routes\n"
	),
}


class TestCoverStore(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.user = utils.make_user("coverstore", "d2tcoverstore")
		cls.addClassCleanup(utils.drop_user, cls.user)

	def setUp(self):
		self.doc = utils.make_prototype(self.user, "d2t-cover-store", files=TREE)
		self.addCleanup(utils.drop_prototype, self.doc.name)

	def row(self) -> dict:
		with set_user(self.user):
			return next(r for r in api.list_prototypes() if r["name"] == self.doc.name)

	def test_an_upload_is_the_cover_in_both_themes(self):
		covers.set_image(self.doc.name, picture())

		row = self.row()
		self.assertEqual(row["cover"], "image")
		self.assertEqual(row["thumbnail"]["light"], row["thumbnail"]["dark"])
		self.assertIn("/cover.jpg?rev=", row["thumbnail"]["light"])

	def test_a_prototype_with_no_picture_yet_takes_an_upload(self):
		"""No results: nothing captured, and the card still shows the upload."""
		self.assertEqual(thumbnails.state(self.doc.name), "missing")
		covers.set_image(self.doc.name, picture())

		self.assertIsNotNone(self.row()["thumbnail"])

	def test_the_cover_lives_beside_the_pictures_not_in_the_tree(self):
		before = prototype_files.list_files(self.doc.name)
		covers.set_image(self.doc.name, picture())

		self.assertTrue(os.path.isfile(os.path.join(thumbnails.thumb_dir(self.doc.name), covers.IMAGE)))
		self.assertEqual(prototype_files.list_files(self.doc.name), before)

	def test_every_upload_is_stored_as_one_jpeg(self):
		for fmt in ("PNG", "JPEG", "WEBP"):
			with self.subTest(fmt=fmt):
				covers.set_image(self.doc.name, picture(fmt))
				with Image.open(io.BytesIO(covers.read_image(self.doc.name))) as stored:
					self.assertEqual(stored.format, "JPEG")

	def test_transparency_is_laid_on_white(self):
		out = io.BytesIO()
		Image.new("RGBA", (64, 40), (0, 0, 0, 0)).save(out, "PNG")
		covers.set_image(self.doc.name, out.getvalue())

		with Image.open(io.BytesIO(covers.read_image(self.doc.name))) as stored:
			self.assertTrue(all(channel > 250 for channel in stored.getpixel((10, 10))))

	def test_the_camera_rotation_is_kept(self):
		exif = Image.Exif()
		exif[0x0112] = 6  # Orientation: turn 90 degrees to view.
		settings = covers.set_image(self.doc.name, picture("JPEG", exif=exif.tobytes()))

		self.assertEqual((settings["width"], settings["height"]), (40, 64))

	def test_the_stored_picture_is_re_encoded_without_metadata(self):
		exif = Image.Exif()
		exif[0x010F] = "SecretCam"
		covers.set_image(self.doc.name, picture("JPEG", exif=exif.tobytes()))

		with Image.open(io.BytesIO(covers.read_image(self.doc.name))) as stored:
			self.assertEqual(len(stored.getexif()), 0)
			self.assertNotIn("icc_profile", stored.info)

	def test_a_big_picture_is_shrunk_and_its_size_kept(self):
		settings = covers.set_image(self.doc.name, picture(size=(4000, 2500)))

		self.assertEqual((settings["width"], settings["height"]), (1600, 1000))

	def test_wrong_files_are_refused_with_the_reason(self):
		cases = {
			"Use a PNG, JPG or WebP image.": [picture("GIF"), b"not an image", b""],
			"That image is over 5 MB. Use one under 5 MB.": [b"x" * (covers.MAX_BYTES + 1)],
		}
		for message, payloads in cases.items():
			for data in payloads:
				with self.subTest(message=message), self.assertRaises(frappe.ValidationError) as caught:
					covers.set_image(self.doc.name, data)
				self.assertIn(message, str(caught.exception))

		self.assertIsNone(covers.kind(covers.get(self.doc.name)))

	def test_a_capture_never_overwrites_the_upload(self):
		covers.set_image(self.doc.name, picture())
		before = covers.read_image(self.doc.name)

		thumbnails.store(
			self.doc.name, [shot("light"), shot("dark")], prototype_files.revision(self.doc.name)
		)

		self.assertEqual(covers.read_image(self.doc.name), before)
		self.assertEqual(self.row()["cover"], "image")

	def test_the_latest_choice_wins(self):
		"""One cover at a time: a page after an upload drops the upload, and the other way round."""
		covers.set_image(self.doc.name, picture())
		covers.set_route(self.doc.name, "/cover")
		self.assertEqual(covers.get(self.doc.name), {"route": "/cover"})
		self.assertIsNone(covers.read_image(self.doc.name))

		covers.set_image(self.doc.name, picture())
		self.assertEqual(covers.kind(covers.get(self.doc.name)), "image")
		self.assertNotIn("route", covers.get(self.doc.name))

	def test_remove_clears_either_kind(self):
		for choose in (covers.set_image, covers.set_route):
			with self.subTest(kind=choose.__name__):
				choose(self.doc.name, picture() if choose is covers.set_image else "/cover")
				covers.clear(self.doc.name)
				self.assertEqual(covers.get(self.doc.name), {})

	def test_after_remove_the_card_is_the_picture_of_the_landing_page(self):
		thumbnails.store(self.doc.name, [shot("light")], prototype_files.revision(self.doc.name))
		covers.set_image(self.doc.name, picture())
		covers.clear(self.doc.name)

		row = self.row()
		self.assertIsNone(row["cover"])
		self.assertIn("/light.png", row["thumbnail"]["light"])

	def test_a_route_makes_the_picture_of_the_landing_page_stale(self):
		rev = prototype_files.revision(self.doc.name)
		thumbnails.store(self.doc.name, [shot("light")], rev)
		self.assertEqual(thumbnails.state(self.doc.name), "fresh")

		covers.set_route(self.doc.name, "/cover")
		self.assertEqual(thumbnails.state(self.doc.name), "stale")

		thumbnails.store(self.doc.name, [shot("light")], rev, "/cover")
		self.assertEqual(thumbnails.state(self.doc.name), "fresh")

	def test_removing_a_route_cover_drops_the_pictures_of_that_route(self):
		"""They are of the cover page, and the card must not show it under "Cover removed"."""
		covers.set_route(self.doc.name, "/cover")
		thumbnails.store(self.doc.name, [shot("light")], prototype_files.revision(self.doc.name), "/cover")

		covers.clear(self.doc.name)

		self.assertEqual(thumbnails.state(self.doc.name), "missing")
		self.assertIsNone(self.row()["thumbnail"])

	def test_a_route_must_be_a_static_path(self):
		for route in ("cover", "/users/:id", "/files/*", "//evil", "/a b"):
			with self.subTest(route=route), self.assertRaises(frappe.ValidationError):
				covers.set_route(self.doc.name, route)

	def test_a_capture_of_a_choice_since_changed_stores_nothing(self):
		"""Remove cover while the browser is open must not bring the removed cover back."""
		covers.set_route(self.doc.name, "/cover")

		def run(*args, **kwargs):
			covers.clear(self.doc.name)
			return {"thumbnails": [shot("light"), shot("dark")]}

		with patch("sketch.checkd.run", side_effect=run):
			self.assertEqual(thumbnails.capture(self.doc.name), [])

		self.assertEqual(thumbnails.state(self.doc.name), "missing")

	def test_an_uploaded_cover_asks_for_no_capture(self):
		covers.set_image(self.doc.name, picture())
		with (
			patch("frappe.utils.background_jobs.is_job_enqueued", return_value=False),
			patch.object(frappe, "enqueue") as enqueue,
		):
			thumbnails.request_refresh(self.doc.name)

		enqueue.assert_not_called()

	def test_the_patch_marks_every_card_stale_and_keeps_its_url(self):
		thumbnails.store(self.doc.name, [shot("light")], prototype_files.revision(self.doc.name))
		stamp = thumbnails.stamp(self.doc.name)
		self.assertEqual(thumbnails.state(self.doc.name), "fresh")

		recapture_cards_of_the_landing_page.execute()

		self.assertEqual(thumbnails.state(self.doc.name), "stale")
		self.assertEqual(thumbnails.stamp(self.doc.name), stamp)


class TestCoverApi(IntegrationTestCase):
	"""`upload_cover` and `remove_cover`: the owner and invited editors, nobody else."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("coverown", "d2tcoverown")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.editor = utils.make_user("coveredit", "d2tcoveredit")
		cls.addClassCleanup(utils.drop_user, cls.editor)
		cls.reader = utils.make_user("coverread", "d2tcoverread")
		cls.addClassCleanup(utils.drop_user, cls.reader)
		cls.username = utils.username_of(cls.owner)

	def setUp(self):
		utils.require_webserver()
		self.doc = utils.make_prototype(self.owner, "d2t-cover-api", files=TREE, is_public=True)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		with set_user(self.owner):
			api.invite_editor(self.doc.slug, utils.username_of(self.editor))
		frappe.db.commit()

	def upload(self, user: str | None, data: bytes, username: str = "", name: str = "cover.png"):
		headers = utils.api_auth_header(user) if user else {}
		return utils.request(
			"POST",
			f"/api/method/sketch.api.upload_cover?slug={self.doc.slug}&username={username}",
			headers=headers,
			files={"file": (name, data)},
		)

	def test_the_owner_uploads_and_gets_the_new_row(self):
		answer = self.upload(self.owner, picture())

		self.assertEqual(answer.status_code, 200, answer.text[:400])
		row = answer.json()["message"]
		self.assertEqual(row["cover"], "image")
		self.assertIn("/cover.jpg?rev=", row["thumbnail"]["light"])

	def test_an_invited_editor_uploads_through_the_owners_address(self):
		answer = self.upload(self.editor, picture(), username=self.username)

		self.assertEqual(answer.status_code, 200, answer.text[:400])
		self.assertEqual(answer.json()["message"]["owner"]["username"], self.username)
		self.assertEqual(covers.kind(covers.get(self.doc.name)), "image")

	def test_a_reader_who_is_not_an_editor_is_refused(self):
		"""Limited permissions: the Prototype is public, so they see the card, and may not change it."""
		for user in (self.reader, None):
			with self.subTest(user=user):
				answer = self.upload(user, picture(), username=self.username)
				self.assertNotEqual(answer.status_code, 200, answer.text[:400])

		self.assertIsNone(covers.kind(covers.get(self.doc.name)))

	def test_a_reader_cannot_remove_it_either(self):
		covers.set_image(self.doc.name, picture())
		with set_user(self.reader), self.assertRaises(frappe.DoesNotExistError):
			api.remove_cover(self.doc.slug, self.username)

		self.assertEqual(covers.kind(covers.get(self.doc.name)), "image")

	def test_the_server_refuses_a_wrong_file_with_the_reason(self):
		answer = self.upload(self.owner, picture("GIF"), name="cover.gif")

		self.assertEqual(answer.status_code, 417, answer.text[:400])
		self.assertIn("Use a PNG, JPG or WebP image.", answer.text)

	def test_remove_goes_back_to_the_automatic_picture(self):
		covers.set_image(self.doc.name, picture())
		with set_user(self.editor):
			row = api.remove_cover(self.doc.slug, self.username)

		self.assertIsNone(row["cover"])
		self.assertIsNone(covers.kind(covers.get(self.doc.name)))

	def test_refresh_preview_is_gone(self):
		self.assertFalse(hasattr(api, "refresh_preview"))


class TestCoverDoor(IntegrationTestCase):
	"""`/t/<username>/<slug>/cover.<ext>`, behind the same ladder as the pictures."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("coverdoor", "d2tcoverdoor")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.username = utils.username_of(cls.owner)
		cls.public = utils.make_prototype(cls.owner, "d2t-cover-pub", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.public.name)
		cls.private = utils.make_prototype(cls.owner, "d2t-cover-priv", files=TREE)
		cls.addClassCleanup(utils.drop_prototype, cls.private.name)
		for doc in (cls.public, cls.private):
			covers.set_image(doc.name, picture("JPEG"))

	def setUp(self):
		utils.require_webserver()

	def get(self, slug: str, leaf: str = "cover.jpg", **kwargs):
		return utils.request("GET", f"/t/{self.username}/{slug}/{leaf}", **kwargs)

	def test_anyone_gets_the_cover_of_a_public_prototype(self):
		answer = self.get("d2t-cover-pub")

		self.assertEqual(answer.status_code, 200, answer.text[:400])
		self.assertEqual(answer.headers["content-type"], "image/jpeg")
		self.assertEqual(answer.content, covers.read_image(self.public.name))

	def test_a_private_cover_is_the_owners_alone(self):
		self.assertEqual(self.get("d2t-cover-priv").status_code, 404)
		answer = self.get("d2t-cover-priv", headers=utils.api_auth_header(self.owner))
		self.assertEqual(answer.status_code, 200, answer.text[:400])

	def test_only_the_current_file_is_served(self):
		self.assertEqual(self.get("d2t-cover-pub", "cover.png").status_code, 404)
		self.assertEqual(self.get("d2t-cover-pub", "cover.gif").status_code, 404)

	def test_the_stamped_url_is_cached_like_a_picture(self):
		stamp = covers.get(self.public.name)["stamp"]
		answer = self.get("d2t-cover-pub", f"cover.jpg?rev={stamp}")

		self.assertEqual(answer.headers["cache-control"], "public, max-age=600")

	def test_the_link_preview_shows_the_cover_at_its_own_size(self):
		with set_user("Guest"):
			renderer = SketchViewerRenderer(path=f"u/{self.username}/d2t-cover-pub")
			self.assertTrue(renderer.can_render())
			html = renderer.head_html()

		self.assertIn(f"/t/{self.username}/d2t-cover-pub/cover.jpg?rev=", html)
		self.assertIn('content="64"', html)
		self.assertIn('content="40"', html)


class TestSetCoverTool(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("covertool", "d2tcovertool")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.stranger = utils.make_user("coverstrange", "d2tcoverstrange")
		cls.addClassCleanup(utils.drop_user, cls.stranger)

	def setUp(self):
		self.doc = utils.make_prototype(self.owner, "d2t-cover-tool", files=COVER_TREE)
		self.addCleanup(utils.drop_prototype, self.doc.name)

	def call(self, user: str | None = None, **arguments) -> dict:
		with set_user(user or self.owner):
			return tools.call_tool("set_cover", {"prototype": self.doc.slug, **arguments})

	def text(self, reply: dict) -> str:
		return reply["content"][0]["text"]

	def test_exactly_one_choice(self):
		for arguments in ({}, {"route": "/cover", "clear": True}, {"clear": False}):
			with self.subTest(arguments=arguments):
				reply = self.call(**arguments)
				self.assertTrue(reply["isError"])
				self.assertIn("exactly one", self.text(reply))

	def test_base64_with_or_without_a_data_url(self):
		raw = base64.b64encode(picture("WEBP")).decode()
		for image in (raw, f"data:image/webp;base64,{raw}"):
			with self.subTest(prefix=image[:5]):
				reply = self.call(image=image)
				self.assertFalse(reply["isError"], reply)
				self.assertEqual(covers.get(self.doc.name)["image"], covers.IMAGE)

	def test_an_image_from_upload_asset(self):
		with set_user(self.owner):
			reply = tools.call_tool(
				"upload_asset",
				{
					"prototype": self.doc.slug,
					"path": "src/assets/cover.js",
					"mime_type": "image/png",
					"data_base64": base64.b64encode(picture()).decode(),
				},
			)
		self.assertFalse(reply["isError"], reply)

		reply = self.call(image="src/assets/cover.js")

		self.assertFalse(reply["isError"], reply)
		self.assertEqual(covers.kind(covers.get(self.doc.name)), "image")

	def test_a_route_the_router_does_not_have_is_refused(self):
		for route in ("/poster", "/users/1"):
			with self.subTest(route=route):
				reply = self.call(route=route)
				self.assertTrue(reply["isError"])
				self.assertIn("src/router.ts", self.text(reply))

	def test_a_route_must_be_the_routers_own_path(self):
		"""checkd matches it exactly, so a near miss would capture `/` and read fresh for ever."""
		for route in ("/cover/", "/Cover"):
			with self.subTest(route=route):
				reply = self.call(route=route)
				self.assertTrue(reply["isError"])
				self.assertEqual(covers.get(self.doc.name), {})

	def test_a_route_and_clear(self):
		reply = self.call(route="/cover")
		self.assertFalse(reply["isError"], reply)
		self.assertEqual(covers.get(self.doc.name), {"route": "/cover"})

		reply = self.call(clear=True)
		self.assertFalse(reply["isError"], reply)
		self.assertIsNone(covers.kind(covers.get(self.doc.name)))

	def test_a_route_after_an_upload_replaces_it(self):
		covers.set_image(self.doc.name, picture())

		reply = self.call(route="/cover")

		self.assertFalse(reply["isError"], reply)
		self.assertEqual(covers.get(self.doc.name), {"route": "/cover"})

	def test_a_stranger_cannot_set_it(self):
		reply = self.call(user=self.stranger, clear=True)

		self.assertTrue(reply["isError"])

	def test_the_description_says_what_to_do_for_a_cover(self):
		description = tools.TOOLS["set_cover"].description

		self.assertIn("/cover", description)
		self.assertIn('route: "/cover"', description)


class TestCoverCapture(IntegrationTestCase):
	"""A cover page is captured in place of `/`. Needs checkd and a Runtime."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.user = utils.make_user("covershot", "d2tcovershot")
		cls.addClassCleanup(utils.drop_user, cls.user)

	def setUp(self):
		utils.require_runtime()
		utils.require_checkd()
		utils.require_webserver()
		self.doc = utils.make_prototype(self.user, "d2t-cover-shot", files=COVER_TREE)
		self.addCleanup(utils.drop_prototype, self.doc.name)

	def test_a_route_cover_is_captured_in_place_of_the_landing_page(self):
		with self.set_user(self.user):
			thumbnails.capture(self.doc.name)
			home = thumbnails.read(self.doc.name, "light")

			covers.set_route(self.doc.name, "/cover")
			written = thumbnails.capture(self.doc.name)

		self.assertEqual(sorted(written), ["dark", "light"])
		self.assertEqual(thumbnails.meta(self.doc.name)["route"], "/cover")
		self.assertEqual(thumbnails.state(self.doc.name), "fresh")
		self.assertNotEqual(thumbnails.read(self.doc.name, "light"), home)
		with open(os.path.join(thumbnails.thumb_dir(self.doc.name), covers.SETTINGS)) as handle:
			self.assertEqual(json.load(handle), {"route": "/cover"})

	def test_a_cover_page_that_is_gone_falls_back_to_the_landing_page(self):
		"""The agent deleted or renamed /cover after setting it. The card shows `/`, not a blank
		page, and the picture is fresh, so a gallery read does not capture it again and again."""
		with self.set_user(self.user):
			thumbnails.capture(self.doc.name)
			home = thumbnails.read(self.doc.name, "light")

			covers.set_route(self.doc.name, "/cover")
			prototype_files.write_files(
				self.doc.name, [{"path": "src/router.ts", "content": MOUNTING_TREE["src/router.ts"]}]
			)
			thumbnails.capture(self.doc.name)

		# Compared by digest, so a failure prints two short lines and not two PNGs.
		self.assertEqual(digest(thumbnails.read(self.doc.name, "light")), digest(home))
		self.assertEqual(thumbnails.state(self.doc.name), "fresh")
