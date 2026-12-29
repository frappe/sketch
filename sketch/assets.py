"""Embed uploaded images in importable modules inside the prototype tree."""

import base64
import binascii
import io
import json
import struct
import xml.etree.ElementTree as ET

import frappe
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

MAX_ASSET_BYTES = 512_000
MIME_FORMATS = {
	"image/png": "PNG",
	"image/jpeg": "JPEG",
	"image/gif": "GIF",
	"image/webp": "WEBP",
	"image/svg+xml": "SVG",
}


def image_module(data_base64: str, mime_type: str) -> str:
	"""Validate an image and export its data URL. No server-side URL fetches."""
	if mime_type not in MIME_FORMATS:
		frappe.throw("mime_type must be image/png, image/jpeg, image/gif, image/webp, or image/svg+xml")
	try:
		raw = base64.b64decode(data_base64, validate=True)
	except (binascii.Error, ValueError):
		frappe.throw("data_base64 must contain valid base64 without a data URL prefix")
	if not raw or len(raw) > MAX_ASSET_BYTES:
		frappe.throw(f"An image must contain between 1 and {MAX_ASSET_BYTES} bytes")

	try:
		if mime_type == "image/svg+xml":
			text = raw.decode("utf-8")
			if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
				raise ValueError("SVG declarations are not supported")
			if ET.fromstring(text).tag not in ("svg", "{http://www.w3.org/2000/svg}svg"):
				raise ValueError("not an SVG")
		else:
			with Image.open(io.BytesIO(raw)) as image:
				if image.format != MIME_FORMATS[mime_type]:
					raise ValueError("image format does not match mime_type")
				image.verify()
			raw = without_metadata(raw)
	except (
		ValueError,
		SyntaxError,
		struct.error,
		ET.ParseError,
		UnidentifiedImageError,
		OSError,
		Image.DecompressionBombError,
	):
		frappe.throw("data_base64 must contain a valid image matching mime_type")

	url = f"data:{mime_type};base64,{base64.b64encode(raw).decode('ascii')}"
	return f"export default {json.dumps(url)};\n"


#: What Pillow finds in a picture that says where, when and with what it was taken.
METADATA = {"exif", "xmp", "XML:com.adobe.xmp", "Raw profile type exif", "photoshop"}
#: Decoding costs memory by the pixel, and 500 KB can hold any number of flat ones.
MAX_CLEAN_PIXELS = 40_000_000


def without_metadata(raw: bytes) -> bytes:
	"""The picture without its EXIF and XMP: a phone photo names the place it was taken, and everyone who
	opens the Prototype receives the file. A picture that carries none is returned as it came."""
	with Image.open(io.BytesIO(raw)) as image:
		if not METADATA & set(image.info) and not image.getexif():
			return raw

		if image.width * image.height > MAX_CLEAN_PIXELS:
			raise ValueError("too many pixels")

		image.load()
		kept = {key: value for key, value in image.info.items() if key not in METADATA}
		icc_profile = image.info.get("icc_profile")
		out = io.BytesIO()
		if image.format == "JPEG":
			upright = ImageOps.exif_transpose(image)
			upright.info = {}
			# Its own tables, so it keeps its quality and about its size.
			upright.save(out, "JPEG", qtables=image.quantization, icc_profile=icc_profile)
		else:
			options = {}
			picture = image
			if getattr(image, "n_frames", 1) > 1:
				options = {"save_all": True, "duration": _durations(image)}
			else:
				picture = ImageOps.exif_transpose(image)
				picture.info = kept
			if image.format == "WEBP":
				options["quality"] = 95
			picture.save(out, image.format, exif=b"", icc_profile=icc_profile, **options)

		return out.getvalue()


def _durations(image) -> list[int]:
	"""How long each frame of an animation shows, in milliseconds."""
	found = []
	for frame in ImageSequence.Iterator(image):
		frame.load()
		found.append(int(frame.info.get("duration", 0)))
	image.seek(0)
	return found
