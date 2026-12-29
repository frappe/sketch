# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""An uploaded picture keeps nothing that says where, when or with what it was taken, and looks the same.

The metadata bytes go and the rest of the file stays byte for byte (`sketch.image_metadata`), so every case
goes through the upload's own door, `assets.image_module`, with decoding forbidden.
"""

import base64
import io
import json
import struct
import zlib
from unittest.mock import patch

from frappe.tests import IntegrationTestCase
from PIL import Image, ImageFile, ImageSequence

from sketch import assets, image_metadata

#: The words no stored picture may hold.
CAMERA, PLACE = "Sketch Test Camera", "Secret Street"
XMP = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><place>Secret Street</place></x:xmpmeta>'
COLOURS = ("red", "blue", "green")
ORIENTATION = 0x0112


def exif(turn: int | None = None) -> bytes:
	block = Image.Exif()
	block[0x0110] = CAMERA  # Model
	block[0x8825] = {1: "N", 2: (12.0, 58.0, 0.0), 3: "E", 4: (77.0, 35.0, 0.0)}  # GPSInfo
	if turn:
		block[ORIENTATION] = turn
	return block.tobytes()


def picture(kind: str, **options) -> bytes:
	"""20 by 10, with an edge of two strong colours down the middle."""
	image = Image.new("RGB", (20, 10), "red")
	image.paste("blue", (9, 0, 20, 10))
	out = io.BytesIO()
	image.save(out, kind, **options)
	return out.getvalue()


def animation(kind: str, **options) -> bytes:
	frames = [Image.new("RGB", (20, 10), colour) for colour in COLOURS]
	out = io.BytesIO()
	frames[0].save(
		out, kind, save_all=True, append_images=frames[1:], duration=[120, 80, 200], loop=1, **options
	)
	return out.getvalue()


def png_chunk(kind: bytes, data: bytes) -> bytes:
	return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def with_chunk(raw: bytes, before: bytes, *chunk) -> bytes:
	"""A PNG with one more chunk, ahead of the first one of the kind `before`."""
	at = raw.index(before) - 4
	return raw[:at] + png_chunk(*chunk) + raw[at:]


def with_segment(raw: bytes, marker: int, data: bytes) -> bytes:
	"""A JPEG with one more segment, right after its start."""
	return raw[:2] + bytes([0xFF, marker]) + struct.pack(">H", len(data) + 2) + data + raw[2:]


def looks(raw: bytes) -> dict:
	"""Everything a browser draws from the file, without the turn."""
	with Image.open(io.BytesIO(raw)) as image:
		found = {key: image.info.get(key) for key in ("loop", "gamma", "icc_profile", "transparency")}
		found["sampling"] = getattr(image, "layer", None)
		found["frames"] = [
			(frame.convert("RGBA").tobytes(), frame.size, frame.info.get("duration"))
			for frame in ImageSequence.Iterator(image)
		]
	return found


def turn_of(raw: bytes) -> dict:
	with Image.open(io.BytesIO(raw)) as image:
		return dict(image.getexif())


class TestImageMetadata(IntegrationTestCase):
	def stored(self, raw: bytes, kind: str) -> bytes:
		"""The bytes an upload is stored as. Nothing on the way may decode the picture."""
		with patch.object(ImageFile.ImageFile, "load", side_effect=AssertionError("the picture was decoded")):
			module = assets.image_module(base64.b64encode(raw).decode(), f"image/{kind.lower()}")
		url = json.loads(module.removeprefix("export default ").removesuffix(";\n"))
		return base64.b64decode(url.split(",", 1)[1])

	def assert_clean(self, raw: bytes, kind: str) -> bytes:
		stored = self.stored(raw, kind)
		for word in (CAMERA, PLACE):
			self.assertNotIn(word.encode(), stored)
			self.assertNotIn(word.encode().hex().encode(), stored)
		self.assertLess(len(stored), len(raw))
		self.assertEqual(looks(stored), looks(raw))
		return stored

	def test_a_photo_loses_its_metadata_and_nothing_else(self):
		photo = picture("JPEG", quality=92, subsampling=0, icc_profile=b"a profile", exif=exif(), xmp=XMP)
		self.assert_clean(photo, "JPEG")
		for marker, data in (
			(0xE0, b"JFXX\0" + PLACE.encode()),
			(0xE2, b"MPF\0" + PLACE.encode()),
			(0xE4, b"maker" + PLACE.encode()),
			(0xED, b"Photoshop 3.0\0" + PLACE.encode()),
			(0xFE, PLACE.encode()),
		):
			with self.subTest(marker=marker):
				self.assert_clean(with_segment(picture("JPEG", progressive=True), marker, data), "JPEG")

	def test_nothing_after_the_end_of_a_picture_is_kept(self):
		for raw, kind in ((picture("JPEG"), "JPEG"), (picture("PNG"), "PNG"), (picture("GIF"), "GIF")):
			with self.subTest(kind=kind):
				self.assertEqual(self.assert_clean(raw + PLACE.encode(), kind), raw)

	def test_a_png_loses_it_wherever_it_stands(self):
		plain = picture("PNG")
		told = PLACE.encode()
		chunks = [
			(b"eXIf", exif()[6:]),
			(b"tIME", struct.pack(">HBBBBB", 2026, 1, 1, 0, 0, 0)),
			(b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0" + XMP),
			*(
				(b"tEXt", b"Raw profile type " + key + b"\0" + told.hex().encode())
				for key in (b"exif", b"xmp", b"iptc", b"APP1")
			),
			(b"tEXt", b"Comment\0" + told),
			(b"zTXt", b"Comment\0\0" + zlib.compress(told)),
		]
		for chunk in chunks:
			for before in (b"IDAT", b"IEND"):
				with self.subTest(chunk=chunk[:2], before=before):
					self.assertEqual(self.assert_clean(with_chunk(plain, before, *chunk), "PNG"), plain)

	def test_a_png_keeps_its_colour(self):
		raw = with_chunk(
			picture("PNG", exif=exif(), icc_profile=b"a profile"),
			b"IDAT",
			b"gAMA",
			struct.pack(">I", 100_000),
		)
		self.assertEqual(looks(self.assert_clean(raw, "PNG"))["gamma"], 1.0)

	def test_a_webp_stays_as_it_was_encoded(self):
		for lossless, chunk in ((True, b"VP8L"), (False, b"VP8 ")):
			with self.subTest(chunk=chunk):
				raw = picture("WEBP", lossless=lossless, quality=50, exif=exif(), xmp=XMP)
				stored = self.assert_clean(raw, "WEBP")
				self.assertIn(chunk, stored)
				self.assertEqual(struct.unpack_from("<I", stored, 4)[0], len(stored) - 8)
				self.assertEqual(stored[20] & 0x0C, 0, "the header says there is no EXIF and no XMP")

	def test_an_animation_keeps_its_frames_its_pace_and_how_often_it_plays(self):
		gif = animation("GIF")
		xmp = b"\x21\xff\x0bXMP DataXMP" + XMP + b"\x01" + bytes(range(255, -1, -1)) + b"\0"
		at = gif.index(b"\x21\xf9")
		note = b"\x21\xfe" + bytes([len(PLACE)]) + PLACE.encode() + b"\0"
		for raw, kind in (
			(animation("PNG", exif=exif()), "PNG"),
			(animation("WEBP", exif=exif(), xmp=XMP), "WEBP"),
			(gif[:at] + xmp + note + gif[at:], "GIF"),
		):
			with self.subTest(kind=kind):
				kept = looks(self.assert_clean(raw, kind))
				self.assertEqual([frame[2] for frame in kept["frames"]], [120, 80, 200])
				self.assertEqual(kept["loop"], 1)

	def test_a_turned_picture_keeps_only_its_turn(self):
		for kind in ("JPEG", "PNG", "WEBP"):
			with self.subTest(kind=kind):
				stored = self.assert_clean(picture(kind, exif=exif(turn=6)), kind)
				self.assertEqual(turn_of(stored), {ORIENTATION: 6})
				self.assertEqual(turn_of(self.stored(picture(kind, exif=exif(turn=1)), kind)), {})

	def test_a_turn_only_xmp_names_turns_nothing(self):
		"""A browser reads the turn from EXIF alone, so such a photo showed upright before."""
		turned = XMP.replace(b"<place>", b'<r tiff:Orientation="6"/><place>')
		self.assertEqual(turn_of(self.assert_clean(picture("JPEG", xmp=turned), "JPEG")), {})

	def test_only_the_first_exif_block_of_a_photo_counts(self):
		"""As in a browser: the second must not become the first."""
		raw = with_segment(picture("JPEG", exif=exif(turn=6)), 0xE1, exif())
		self.assertEqual(turn_of(self.assert_clean(raw, "JPEG")), {})

	def test_a_picture_with_no_metadata_is_kept_as_it_came(self):
		for kind in ("JPEG", "PNG", "WEBP", "GIF"):
			for raw in (
				picture(kind),
				animation(kind) if kind != "JPEG" else picture(kind, progressive=True),
			):
				with self.subTest(kind=kind):
					self.assertEqual(self.stored(raw, kind), raw)

	def test_a_file_whose_structure_does_not_parse_is_never_cut_up(self):
		noted = picture("GIF", comment=PLACE.encode())
		for raw, kind in (
			(noted[:-8], "GIF"),
			(picture("PNG", exif=exif())[:-20], "PNG"),
			(picture("WEBP", exif=exif())[:-20], "WEBP"),
			(b"\xff\xd8\xff\xe1\xff\xff", "JPEG"),
			(b"", "JPEG"),
		):
			with self.subTest(kind=kind):
				self.assertEqual(image_metadata.strip(raw, kind), raw)

	def test_a_tiny_file_with_many_large_frames_is_not_decoded(self):
		"""Each frame costs a few bytes in the file and megabytes once decoded. `stored` forbids the decoding."""
		frames = [Image.new("1", (2000, 2000), colour) for colour in (0, 1, 0)]
		out = io.BytesIO()
		frames[0].save(out, "PNG", save_all=True, append_images=frames[1:], exif=exif())
		self.assertNotIn(CAMERA.encode(), self.stored(out.getvalue(), "PNG"))
