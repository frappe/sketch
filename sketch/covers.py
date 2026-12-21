# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A card cover the owner chose, in place of the automatic picture of `/`.

Two kinds, and the card shows the first one set:

    image   a picture someone uploaded. One file for both themes.
    route   a page of the Prototype, such as `/cover`. `sketch/thumbnails.py`
            captures it in place of `/`, light and dark, on every change.
    neither the automatic picture of `/`.

Both live in `cover.json` beside the automatic pictures, in
`private/files/sketch-thumbs/<name>/`, never in the source tree. The image is
`cover.<ext>` in the same folder. `sketch/thumbnail.py` serves it through the
same door and the same access ladder as the automatic pictures.
"""

import io
import json
import os
import re
import time

import frappe
from frappe import _

from sketch import thumbnails

#: The sidecar that holds the cover settings.
SETTINGS = "cover.json"

MAX_BYTES = 5 * 1024 * 1024

#: Pillow format name to the stored extension. One cover serves every reader,
#: so it keeps the format it came in: a JPEG photo stays small, a PNG keeps its
#: transparency.
FORMATS = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}

#: Twice the 1280x800 card frame. A bigger picture is shrunk to fit.
MAX_SIDE = 2560

#: Refused before any pixel is decoded, so a small file that claims to be huge costs nothing.
MAX_PIXELS = 40_000_000

#: A concrete path the router can serve, with no parameter and no wildcard.
ROUTE = re.compile(r"^/[A-Za-z0-9_\-./~]*$")


def get(name: str) -> dict:
	"""The settings: `image`, `width`, `height`, `stamp` for an upload, `route` for a page. `{}` for none."""
	try:
		with open(os.path.join(thumbnails.thumb_dir(name), SETTINGS), encoding="utf-8") as handle:
			loaded = json.load(handle)
	except (OSError, ValueError):
		return {}

	return loaded if isinstance(loaded, dict) else {}


def kind(name: str) -> str | None:
	""" "image", "route", or None for the automatic picture of `/`. An image wins over a route."""
	settings = get(name)
	if settings.get("image"):
		return "image"

	return "route" if settings.get("route") else None


def route(name: str) -> str | None:
	"""The page the automatic capture takes in place of `/`, or None."""
	return get(name).get("route") or None


def set_image(name: str, data: bytes | None) -> dict:
	"""Make `data` the cover. Refuses anything but a PNG, JPG or WebP under `MAX_BYTES`.

	The bytes are re-encoded, never stored as sent: the picture is served from
	this origin to anyone who may see the card, so it carries no metadata (EXIF,
	GPS) and nothing that only claims to be an image.
	"""
	if not data:
		frappe.throw(_("Use a PNG, JPG or WebP image."), frappe.ValidationError)
	if len(data) > MAX_BYTES:
		frappe.throw(_("That image is over 5 MB. Use one under 5 MB."), frappe.ValidationError)

	clean, ext, size = _clean(data)
	folder = thumbnails.thumb_dir(name)
	os.makedirs(folder, exist_ok=True)
	_write(os.path.join(folder, f"cover.{ext}"), clean)
	_drop_images(folder, keep=f"cover.{ext}")

	settings = get(name)
	settings.update(
		{"image": f"cover.{ext}", "width": size[0], "height": size[1], "stamp": str(time.time_ns())}
	)
	_save(name, settings)
	return settings


def set_route(name: str, path: str) -> dict:
	"""Capture `path` for the card in place of `/`. The next capture takes it."""
	if not isinstance(path, str) or not ROUTE.match(path) or "//" in path or len(path) > 200:
		frappe.throw(
			_("route must be a static page path such as /cover, with no :param or *."),
			frappe.ValidationError,
		)

	settings = get(name)
	settings["route"] = path
	_save(name, settings)
	thumbnails.request_refresh(name)
	return settings


def clear(name: str) -> None:
	"""Back to the automatic picture of `/`. Clears an image and a route alike.

	The pictures a route cover captured are of that route, so they go too: the
	card shows its placeholder until the background capture of `/` lands,
	rather than the old cover under a "Cover removed" toast.
	"""
	folder = thumbnails.thumb_dir(name)
	_drop_images(folder)
	try:
		os.remove(os.path.join(folder, SETTINGS))
	except FileNotFoundError:
		pass

	if thumbnails.meta(name).get("route"):
		thumbnails.forget_pictures(name)

	thumbnails.request_refresh(name)


def read_image(name: str, leaf: str) -> bytes | None:
	"""The uploaded cover's bytes when `leaf` is its current file name, else None."""
	if not leaf or get(name).get("image") != leaf:
		return None

	try:
		with open(os.path.join(thumbnails.thumb_dir(name), leaf), "rb") as handle:
			return handle.read()
	except OSError:
		return None


def image_leaves() -> tuple[str, ...]:
	"""Every file name an uploaded cover can have."""
	return tuple(f"cover.{ext}" for ext in FORMATS.values())


def _clean(data: bytes) -> tuple[bytes, str, tuple[int, int]]:
	"""Re-encode an accepted picture. Returns its bytes, extension and size."""
	from PIL import Image, ImageOps

	try:
		with Image.open(io.BytesIO(data)) as image:
			image_format = image.format
			if image_format not in FORMATS:
				_refuse_type()
			if image.width * image.height > MAX_PIXELS:
				frappe.throw(
					_("That image is too large. Use one under 40 megapixels."), frappe.ValidationError
				)
			image.load()
			picture = ImageOps.exif_transpose(image)
	except frappe.ValidationError:
		raise
	except Exception:
		# A broken file, a header with no picture, or a decompression bomb.
		_refuse_type()

	if "transparency" in picture.info:
		picture = picture.convert("RGBA")
	icc_profile = picture.info.get("icc_profile") if picture.mode in ("P", "RGB", "RGBA") else None
	picture.thumbnail((MAX_SIDE, MAX_SIDE))
	picture.info = {}

	out = io.BytesIO()
	if image_format == "JPEG":
		picture.convert("RGB").save(out, "JPEG", quality=85, optimize=True, icc_profile=icc_profile)
	else:
		if picture.mode not in ("L", "LA", "P", "RGB", "RGBA"):
			picture = picture.convert("RGBA")
		options = {"quality": 85} if image_format == "WEBP" else {"optimize": True}
		picture.save(out, image_format, icc_profile=icc_profile, **options)

	return out.getvalue(), FORMATS[image_format], picture.size


def _refuse_type():
	frappe.throw(_("Use a PNG, JPG or WebP image."), frappe.ValidationError)


def _save(name: str, settings: dict) -> None:
	folder = thumbnails.thumb_dir(name)
	os.makedirs(folder, exist_ok=True)
	_write(os.path.join(folder, SETTINGS), json.dumps(settings).encode())


def _write(path: str, data: bytes) -> None:
	"""Written whole, then moved into place, so a reader never gets half a file."""
	partial = f"{path}.part"
	with open(partial, "wb") as handle:
		handle.write(data)
	os.replace(partial, path)


def _drop_images(folder: str, keep: str | None = None) -> None:
	for leaf in image_leaves():
		if leaf != keep:
			try:
				os.remove(os.path.join(folder, leaf))
			except FileNotFoundError:
				pass
