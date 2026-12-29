# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Pictures an agent sends with curl: who may put one down, what is kept of it, and who may take it.

The first class goes over HTTP with no session at all, as `curl` does.
"""

import base64
import io
from unittest.mock import patch

import frappe
import requests
from frappe.tests import IntegrationTestCase, set_user
from PIL import Image, ImageCms, ImageFile, PngImagePlugin

from sketch import assets, pictures, prototype_files
from sketch.mcp import tools
from sketch.tests import utils
from sketch.tests.test_create_page import PAGE, CreatePageCase

UNKNOWN = "0" * 32


def picture(size=(40, 30), kind="PNG", colour="red", **options) -> bytes:
	out = io.BytesIO()
	Image.new("RGB", size, colour).save(out, kind, **options)
	return out.getvalue()


def noise(size) -> bytes:
	out = io.BytesIO()
	Image.effect_noise(size, 90).convert("RGB").save(out, "PNG")
	return out.getvalue()


def opened(module: str) -> Image.Image:
	url = module.removeprefix("export default ").strip().rstrip(";").strip('"')
	head, data = url.split(",")
	assert head == "data:image/webp;base64", head
	return Image.open(io.BytesIO(base64.b64decode(data)))


class TestSending(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("pics", "d2tpics")
		cls.addClassCleanup(utils.drop_user, cls.owner)

	def setUp(self):
		super().setUp()
		frappe.set_user(self.owner)
		self.addCleanup(frappe.set_user, "Administrator")

	def refused(self, held: str, raw: bytes, saying: str):
		with self.assertRaises(pictures.Refused) as caught:
			pictures._receive(held, raw)
		self.assertIn(saying, str(caught.exception))

	def test_curl_puts_a_picture_down_with_no_session(self):
		reason = utils.webserver_reason()
		if reason:
			self.skipTest(reason)
		held = pictures.offer(1)[0]
		where = f"http://127.0.0.1:{utils.webserver_port()}/api/method/sketch.pictures.receive"
		send = {"params": {"id": held}, "headers": {"Host": utils.site_host()}, "timeout": 30}

		answer = requests.put(where, data=picture(), **send)
		self.assertEqual((answer.status_code, answer.json()), (200, {"id": held, "width": 40, "height": 30}))
		self.assertEqual(opened(pictures.take(held)).size, (40, 30))

		again = requests.put(where, data=picture(colour="blue"), **send)
		self.assertEqual(again.status_code, 400)
		self.assertIn("already has its picture", again.json()["error"])

		wrong = requests.put(where, data=picture(), **{**send, "params": {"id": UNKNOWN}})
		self.assertEqual(wrong.status_code, 400)
		self.assertIn("not valid", wrong.json()["error"])

	def test_an_id_nobody_was_given_takes_nothing(self):
		self.refused(UNKNOWN, picture(), "not valid")
		self.refused("", picture(), "not valid")

	def test_what_is_not_a_picture_is_refused_and_the_address_still_works(self):
		held = pictures.offer(1)[0]
		self.refused(held, b"", "No picture arrived")
		self.refused(held, b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>", "not a PNG")
		self.refused(held, picture(kind="GIF"), "not a PNG")
		self.assertEqual(pictures._receive(held, picture()), (40, 30))

	def test_half_a_picture_is_refused_whatever_frappe_lets_through(self):
		held = pictures.offer(1)[0]
		for lets_through in (True, False):
			with patch.object(ImageFile, "LOAD_TRUNCATED_IMAGES", lets_through):
				for kind in ("PNG", "JPEG", "WEBP"):
					whole = picture((400, 300), kind=kind)
					with self.subTest(kind=kind, lets_through=lets_through):
						with self.assertRaises(pictures.Refused):
							pictures.redraw(whole[: len(whole) // 2])
						self.assertEqual(pictures.redraw(whole)[1], (400, 300))
		self.refused(held, picture()[:60], "Only a part")

	def test_an_address_is_not_tried_for_ever(self):
		held = pictures.offer(1)[0]
		for _i in range(pictures.MAX_TRIES):
			self.refused(held, b"no", "not a PNG")
		self.refused(held, picture(), "Too many tries")

	def test_a_picture_too_large_is_refused_before_it_is_decoded(self):
		held = pictures.offer(1)[0]
		huge = picture((8000, 6000))
		with patch.object(Image.Image, "load", side_effect=AssertionError("decoded")):
			self.refused(held, huge, "million pixels")
		self.refused(held, b"x" * (pictures.MAX_SENT_BYTES + 1), "MB")

	def test_two_at_once_to_one_address_are_one_picture(self):
		held = pictures.offer(1)[0]
		redraw = pictures.redraw

		def while_another_arrives(raw):
			self.refused(held, picture(colour="blue"), "on its way")
			return redraw(raw)

		with patch.object(pictures, "redraw", while_another_arrives):
			pictures._receive(held, picture((20, 20)))
		self.assertEqual(opened(pictures.take(held)).size, (20, 20))

	def test_an_address_of_someone_disabled_takes_nothing(self):
		gone = utils.make_user("picsgone", "d2tpicsgone")
		self.addCleanup(utils.drop_user, gone)
		with set_user(gone):
			held = pictures.offer(1)[0]
		frappe.db.set_value("User", gone, "enabled", 0)
		self.refused(held, picture(), "not valid")

	def test_the_whole_site_can_only_ask_for_so_many(self):
		with patch.object(pictures.throttle, "allow", side_effect=lambda key, *_: key != "pictures"):
			with self.assertRaisesRegex(frappe.ValidationError, "Too many pictures"):
				pictures.offer(1)

	def test_a_person_can_only_ask_for_so_many(self):
		other = utils.make_user("picsmany", "d2tpicsmany")
		self.addCleanup(utils.drop_user, other)
		with set_user(other):
			pictures.offer(pictures.MAX_HELD)
			with self.assertRaisesRegex(frappe.ValidationError, "Too many pictures"):
				pictures.offer(1)

	def test_a_large_screenshot_is_made_to_fit(self):
		data, size = pictures.redraw(picture((2560, 1720)))
		self.assertEqual(size, (2400, 1613))
		self.assertLessEqual(len(data), assets.MAX_ASSET_BYTES)
		data, size = pictures.redraw(noise((2400, 1600)))
		self.assertLessEqual(len(data), assets.MAX_ASSET_BYTES)
		self.assertLess(size[0], 2400)

	def test_a_huge_colour_profile_does_not_hold_the_server(self):
		"""It was written into every try, so no try was ever small enough, and the loop had no end."""
		# Under the 1 MB that Pillow reads of a PNG's, over what a tree takes of one file.
		profile = b"taken-at-home" * 60_000
		self.assertGreater(len(profile), assets.MAX_ASSET_BYTES)
		for kind in ("PNG", "JPEG", "WEBP"):
			with self.subTest(kind=kind):
				data, size = pictures.redraw(picture(kind=kind, icc_profile=profile))
				self.assertEqual(size, (40, 30))
				self.assertNotIn(b"taken-at-home", data)

	def test_a_jpeg_of_endless_scans_is_refused_before_it_is_decoded(self):
		"""Each scan is 36 bytes and goes over the whole picture again: 4 MB held the server for minutes."""
		real = picture((400, 300), "JPEG", progressive=True)
		self.assertEqual(pictures.redraw(real)[1], (400, 300))
		last = real.rindex(pictures.SCAN)
		endless = real[:last] + real[last:-2] * (pictures.MAX_SCANS + 1) + real[-2:]
		with patch.object(Image.Image, "load", side_effect=AssertionError("decoded")):
			with self.assertRaisesRegex(pictures.Refused, "too many layers"):
				pictures.redraw(endless)

	def test_the_colours_of_another_screen_become_the_webs(self):
		# sRGB with red and green changed places, so a red says it is a green.
		profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
		red, green = profile.index(b"rXYZ"), profile.index(b"gXYZ")
		profile[red : red + 4], profile[green : green + 4] = b"gXYZ", b"rXYZ"
		data = pictures.redraw(picture(colour=(255, 0, 0), icc_profile=bytes(profile)))[0]
		seen = Image.open(io.BytesIO(data))
		self.assertGreater(seen.getpixel((5, 5))[1], 200)
		self.assertNotIn("icc_profile", seen.info)
		data = pictures.redraw(picture(colour=(255, 0, 0), icc_profile=b"no profile"))[0]
		self.assertGreater(Image.open(io.BytesIO(data)).getpixel((5, 5))[0], 240)

	def test_only_a_picture_one_can_see_through_is_kept_smaller(self):
		for alpha, height in ((255, 6000), (128, 4000)):
			out = io.BytesIO()
			Image.new("RGBA", (300, 6000), (9, 9, 9, alpha)).save(out, "PNG")
			self.assertEqual(pictures.redraw(out.getvalue())[1][1], height)

	def test_a_busy_server_says_so(self):
		with (
			patch.object(pictures, "_receive", side_effect=frappe.ServiceUnavailableError),
			patch.object(frappe.local, "request", frappe._dict(get_data=lambda: b""), create=True),
		):
			answer = pictures.receive("x")
		self.assertEqual(answer.status_code, 503)
		self.assertIn("again in a few seconds", answer.get_data(as_text=True))

	def test_a_picture_that_never_fits_is_refused(self):
		with patch.object(assets, "MAX_ASSET_BYTES", 10):
			with self.assertRaisesRegex(pictures.Refused, "small enough"):
				pictures.redraw(picture())

	def test_drawing_is_limited_for_the_whole_site(self):
		self.assertTrue(hasattr(pictures.redraw, "__wrapped__"))

	def test_nothing_the_file_says_about_itself_is_kept(self):
		notes = PngImagePlugin.PngInfo()
		notes.add_text("Comment", "taken-at-home")
		exif = Image.Exif()
		exif[0x010E] = "taken-at-home"
		exif[0x0112] = 6
		self.assertNotIn(b"taken-at-home", pictures.redraw(picture(pnginfo=notes))[0])
		data, size = pictures.redraw(picture(kind="JPEG", exif=exif))
		self.assertNotIn(b"taken-at-home", data)
		self.assertEqual(size, (30, 40), "turned the way the photo says")


class TestTaking(CreatePageCase):
	def held(self) -> str:
		sent = tools.call_tool("picture_links", {"count": 1})
		one = sent["structuredContent"]["pictures"][0]
		self.assertTrue(one["url"].endswith(f"sketch.pictures.receive?id={one['id']}"), one)
		self.assertIn(f"curl -sS -T <file> '{one['url']}'", sent["content"][0]["text"])
		return one["id"]

	def test_a_page_holds_the_pictures_it_was_given(self):
		held = self.held()
		pictures._receive(held, picture())
		page = self.made(self.create(pictures=[{"name": "before", "id": held}]))

		module = prototype_files.read_files(page["id"], ["src/assets/before.js"])[0]["content"]
		self.assertEqual(opened(module).size, (40, 30))
		with self.assertRaisesRegex(frappe.ValidationError, "No picture has"):
			pictures.take(held)

	def test_a_name_used_twice_makes_no_page_and_keeps_the_pictures(self):
		first, second = self.held(), self.held()
		for held in (first, second):
			pictures._receive(held, picture())
		module = {"path": "src/assets/before.js", "content": "export default ''"}
		before = self.owned()
		for call in (
			{"pictures": [{"name": "before", "id": first}, {"name": "before", "id": second}]},
			{"pictures": [{"name": "before", "id": first}], "files": [module]},
		):
			reply = self.create(**call)
			self.assertTrue(reply["isError"])
			self.assertIn("is there twice", reply["content"][0]["text"])
		self.assertEqual(self.owned(), before)
		self.assertEqual(opened(pictures.take(first)).size, (40, 30))

	def test_a_picture_not_sent_or_not_ones_own_makes_no_page(self):
		not_sent = self.held()
		other = utils.make_user("picsother", "d2tpicsother")
		self.addCleanup(utils.drop_user, other)
		with set_user(other):
			theirs = pictures.offer(1)[0]
		pictures._receive(theirs, picture())

		before = self.owned()
		for held, saying in (
			(not_sent, "not been sent"),
			(theirs, "No picture has"),
			(UNKNOWN, "No picture has"),
		):
			reply = self.create(pictures=[{"name": "before", "id": held}])
			self.assertTrue(reply["isError"])
			self.assertIn(saying, reply["content"][0]["text"])
		self.assertEqual(self.owned(), before)

	def test_a_name_is_a_name_and_not_a_path(self):
		held = self.held()
		pictures._receive(held, picture())
		for name in ("../Page", "a/b", "A", "", "x" * 60):
			with self.subTest(name=name):
				self.assertTrue(self.create(pictures=[{"name": name, "id": held}])["isError"])

	def test_upload_asset_takes_one_too(self):
		page = self.made(
			self.create(files=[], vue=PAGE.replace("import { waits } from '../data'", "const waits = 1"))
		)
		held = self.held()
		pictures._receive(held, picture())
		where = {"prototype": page["slug"], "path": "src/assets/after.js"}

		reply = tools.call_tool("upload_asset", {**where, "id": held})
		self.assertFalse(reply["isError"], reply)
		module = prototype_files.read_files(page["id"], ["src/assets/after.js"])[0]["content"]
		self.assertEqual(opened(module).size, (40, 30))
		self.assertTrue(tools.call_tool("upload_asset", where)["isError"], "neither an id nor bytes")

	def test_a_page_says_it_is_one_and_so_does_its_copy(self):
		page = self.made(self.create())
		self.assertEqual(frappe.db.get_value("Sketch Prototype", page["id"], "is_page"), 1)
		plain = tools.call_tool("create_prototype", {"name": "Plain"})["structuredContent"]
		self.assertEqual(frappe.db.get_value("Sketch Prototype", plain["id"], "is_page"), 0)
