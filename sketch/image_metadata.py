# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Take what a picture says about itself out of its file: where, when and with what it was taken.

A phone photo names the place it was taken, and everyone who opens a Prototype receives the file. The
picture is never decoded. Each format is a list of parts, and only the parts a browser draws with are
copied, byte for byte: the pixels, the size, the colour, the frames and their timing. Everything else is
left out (EXIF, XMP, IPTC, comments, maker notes, bytes after the end), whatever its name. One value of
EXIF changes how a picture is drawn, so an EXIF block holding only the orientation stays when it turns
the picture.
"""

import re
import struct
import zlib


class Unreadable(ValueError):
	"""The file does not have the structure of its format."""


def strip(raw: bytes, image_format: str) -> bytes:
	"""The picture without its metadata. One whose structure does not parse is returned as it came."""
	try:
		return b"".join(PARTS[image_format](raw))
	except Unreadable:
		return raw


# ------------------------------------------------------------------------ JPEG

#: The next marker: what stands between two of them is picture data. FF00 is an escaped FF, and FFD0 to
#: FFD7 are the restarts inside a scan.
JPEG_MARKER = re.compile(rb"\xff([^\x00\xff\xd0-\xd7])")
JPEG_START, JPEG_SCAN, JPEG_END = 0xD8, 0xDA, 0xD9
JPEG_COMMENT = 0xFE
EXIF = b"Exif\0\0"


def _jpeg(raw: bytes):
	at, kind, scanned, exif_read = 0, 0, False, False
	while marker := JPEG_MARKER.search(raw, at):
		if kind == JPEG_SCAN:
			yield raw[at : marker.start()]
		kind, at = marker[1][0], marker.end()
		if kind in (0x01, JPEG_START):
			yield marker[0]
			continue

		if kind == JPEG_END:
			yield marker[0]
			return

		size = _unpack(">H", raw, at)
		if size < 2 or at + size > len(raw):
			raise Unreadable

		data = raw[at + 2 : at + size]
		if _draws_jpeg(kind, data):
			yield raw[marker.start() : at + size]
		elif kind == 0xE1 and data.startswith(EXIF[:5]) and not exif_read:
			# A browser reads the first block only.
			exif_read = True
			if kept := _orientation_only(data):
				yield marker[0] + struct.pack(">H", len(kept) + 2) + kept
		scanned = scanned or kind == JPEG_SCAN
		at += size

	# Cut off before its end, which a browser still draws as far as it goes.
	if not scanned:
		raise Unreadable
	if kind == JPEG_SCAN:
		yield raw[at:]


def _draws_jpeg(kind: int, data: bytes) -> bool:
	if kind == 0xE0:
		return data.startswith(b"JFIF\0")
	if kind == 0xE2:
		return data.startswith(b"ICC_PROFILE\0")

	if kind == 0xEE:
		# How the colours are stored.
		return data.startswith(b"Adobe")

	return not (0xE0 <= kind <= 0xEF or kind == JPEG_COMMENT)


# ------------------------------------------------------------------------- PNG

PNG_START = b"\x89PNG\r\n\x1a\n"
#: The optional chunks a browser draws with: transparency, colour, pixel shape and animation.
PNG_DRAWS = {
	*(b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"cICP", b"mDCV", b"mDCv", b"cLLI", b"cLLi"),
	*(b"sBIT", b"bKGD", b"pHYs", b"sPLT", b"hIST", b"acTL", b"fcTL", b"fdAT"),
}


def _png(raw: bytes):
	if not raw.startswith(PNG_START):
		raise Unreadable

	yield PNG_START
	at, kind = len(PNG_START), b""
	while kind != b"IEND":
		size, kind = _unpack(">I", raw, at), raw[at + 4 : at + 8]
		end = at + size + 12
		if end > len(raw):
			raise Unreadable

		# A capital first letter marks a chunk no picture can be drawn without.
		if kind[:1].isupper() or kind in PNG_DRAWS:
			yield raw[at:end]
		elif kind == b"eXIf" and (kept := _orientation_only(raw[at + 8 : end - 4])):
			yield struct.pack(">I", len(kept)) + kind + kept + struct.pack(">I", zlib.crc32(kind + kept))
		at = end


# ------------------------------------------------------------------------ WebP

WEBP_DRAWS = {b"VP8X", b"VP8 ", b"VP8L", b"ALPH", b"ANIM", b"ANMF", b"ICCP"}
#: The bits of VP8X's first byte that say the file holds EXIF and XMP.
WEBP_EXIF, WEBP_XMP = 0x08, 0x04


def _webp(raw: bytes):
	if raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
		raise Unreadable

	chunks, turned = [], False
	at, end = 12, min(len(raw), 8 + _unpack("<I", raw, 4))
	while at < end:
		kind, size = raw[at : at + 4], _unpack("<I", raw, at + 4)
		if at + 8 + size > len(raw):
			raise Unreadable

		if kind in WEBP_DRAWS:
			chunks.append(raw[at : at + 8 + size + size % 2])
		elif kind == b"EXIF" and (kept := _orientation_only(raw[at + 8 : at + 8 + size])):
			chunks.append(kind + struct.pack("<I", len(kept)) + kept)
			turned = True
		at += 8 + size + size % 2

	if chunks and chunks[0].startswith(b"VP8X") and len(chunks[0]) > 8:
		flags = chunks[0][8] & ~(WEBP_XMP if turned else WEBP_XMP | WEBP_EXIF)
		chunks[0] = chunks[0][:8] + bytes([flags]) + chunks[0][9:]

	yield b"RIFF" + struct.pack("<I", 4 + sum(map(len, chunks))) + b"WEBP"
	yield from chunks


# ------------------------------------------------------------------------- GIF

GIF_EXTENSION, GIF_IMAGE, GIF_END = 0x21, 0x2C, 0x3B
#: The two extensions a browser draws with, or may: a frame's timing and transparency, and plain text.
GIF_FRAME, GIF_TEXT, GIF_APPLICATION = 0xF9, 0x01, 0xFF
#: The application blocks a browser draws with: how often the animation plays, and a colour profile.
GIF_DRAWS = (b"\x0bNETSCAPE2.0", b"\x0bANIMEXTS1.0", b"\x0bICCRGBG1012")


def _gif(raw: bytes):
	if raw[:6] not in (b"GIF87a", b"GIF89a"):
		raise Unreadable

	at = 13 + _gif_colours(raw, 10)
	yield raw[:at]
	while at < len(raw):
		start, kind = at, raw[at]
		if kind == GIF_END:
			yield raw[at : at + 1]
			return

		if kind == GIF_IMAGE:
			at = _gif_blocks(raw, at + 11 + _gif_colours(raw, at + 9))
			yield raw[start:at]
		elif kind == GIF_EXTENSION:
			label = _unpack("B", raw, at + 1)
			at = _gif_blocks(raw, at + 2)
			if label in (GIF_FRAME, GIF_TEXT) or (
				label == GIF_APPLICATION and raw.startswith(GIF_DRAWS, start + 2)
			):
				yield raw[start:at]
		else:
			raise Unreadable


def _gif_colours(raw: bytes, at: int) -> int:
	"""How many bytes the colour table takes that the flags at `at` announce."""
	flags = _unpack("B", raw, at)
	return 3 << (flags & 7) + 1 if flags & 0x80 else 0


def _gif_blocks(raw: bytes, at: int) -> int:
	"""Where a run of data blocks that starts at `at` ends: each says its length, and an empty one is the last."""
	while size := _unpack("B", raw, at):
		at += 1 + size

	return at + 1


# ------------------------------------------------------------------------ EXIF

ORIENTATION = 0x0112
SHORT = 3


def _orientation_only(exif: bytes) -> bytes:
	"""The smallest EXIF block with the same orientation, or nothing when it leaves the picture upright."""
	lead = EXIF if exif.startswith(EXIF[:5]) else b""
	turn = _orientation(exif[len(lead) :])
	if not 2 <= turn <= 8:
		return b""

	return lead + struct.pack(">2sHIHHHIHHI", b"MM", 42, 8, 1, ORIENTATION, SHORT, 1, turn, 0, 0)


def _orientation(tiff: bytes) -> int:
	"""The orientation in a block of EXIF, 1 (upright) when it has none. Reads its first table once, and nothing it points at."""
	order = {b"II*\0": "<", b"MM\0*": ">"}.get(tiff[:4])
	if not order:
		return 1

	try:
		table = _unpack(f"{order}I", tiff, 4)
		for row in range(_unpack(f"{order}H", tiff, table)):
			at = table + 2 + row * 12
			if _unpack(f"{order}H", tiff, at) == ORIENTATION:
				one_short = tiff[at + 2 : at + 8] == struct.pack(f"{order}HI", SHORT, 1)
				return _unpack(f"{order}H", tiff, at + 8) if one_short else 1
	except Unreadable:
		pass

	return 1


def _unpack(layout: str, raw: bytes, at: int) -> int:
	try:
		return struct.unpack_from(layout, raw, at)[0]
	except struct.error:
		raise Unreadable from None


PARTS = {"JPEG": _jpeg, "PNG": _png, "WEBP": _webp, "GIF": _gif}
