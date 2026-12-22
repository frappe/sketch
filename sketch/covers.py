# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A card cover the owner chose, in place of the automatic picture of `/`.

One cover at a time, and the latest choice wins:

    image   a picture someone uploaded. One JPEG for both themes.
    route   a page of the Prototype, such as `/cover`. `sketch/thumbnails.py`
            captures it in place of `/`, light and dark, on every change.
    neither the automatic picture of `/`.

The choice lives in `cover.json` beside the automatic pictures, in
`private/files/sketch-thumbs/<name>/`, never in the source tree. The image is
`cover.jpg` in the same folder. `sketch/thumbnail.py` serves it through the
same door and the same access ladder as the automatic pictures.

Readers that need the choice more than once per card take the dict `get`
returns, so one card opens `cover.json` once.
"""

import io
import json
import os
import re
import time

import frappe
from frappe import _

from sketch import thumbnails

#: The sidecar that holds the cover choice.
SETTINGS = "cover.json"

#: The uploaded picture. Always a JPEG: the feed draws it in a ~300px card, and
#: a 1600px PNG of a photo can weigh twenty times as much.
IMAGE = "cover.jpg"

MAX_BYTES = 5 * 1024 * 1024

#: The formats an upload may come in. Each is stored as `IMAGE`.
ACCEPTED = ("PNG", "JPEG", "WEBP")

#: A bigger picture is shrunk to fit. Sharp on a 2x screen at card size, and
#: past the 1200px a link preview draws.
MAX_SIDE = 1600

#: High enough, with full colour resolution, that UI text in a screenshot stays crisp.
QUALITY = 88

#: Refused before any pixel is decoded, so a small file that claims to be huge costs nothing.
MAX_PIXELS = 40_000_000

#: A concrete path the router can serve, with no parameter and no wildcard.
ROUTE = re.compile(r"^/[A-Za-z0-9_\-./~]*$")


def get(name: str) -> dict:
	"""The choice: `image`, `width`, `height`, `stamp` for an upload, or `route` for a page. `{}` for none."""
	try:
		with open(os.path.join(thumbnails.thumb_dir(name), SETTINGS), encoding="utf-8") as handle:
			loaded = json.load(handle)
	except (OSError, ValueError):
		return {}

	return loaded if isinstance(loaded, dict) else {}


def kind(settings: dict) -> str | None:
	""" "image", "route", or None for the automatic picture of `/`."""
	if settings.get("image"):
		return "image"

	return "route" if settings.get("route") else None


def route(settings: dict) -> str | None:
	"""The page the automatic capture takes in place of `/`, or None."""
	return settings.get("route") or None


def image_url(username: str, slug: str, settings: dict) -> str | None:
	"""The path a card or a link preview puts in `src` for the upload, or None when there is none.

	Keyed on the upload's stamp, as `thumbnail.url` is on the capture's.
	"""
	if not settings.get("image"):
		return None

	return f"/t/{username}/{slug}/{IMAGE}?rev={settings.get('stamp', '')}"


def set_image(name: str, data: bytes | None) -> dict:
	"""Make `data` the cover, in place of any page. Refuses anything but a PNG, JPG or WebP under `MAX_BYTES`.

	The bytes are re-encoded, never stored as sent: the picture is served from
	this origin to anyone who may see the card, so it carries no metadata (EXIF,
	GPS) and nothing that only claims to be an image.
	"""
	if not data:
		_refuse_type()
	if len(data) > MAX_BYTES:
		frappe.throw(_("That image is over 5 MB. Use one under 5 MB."), frappe.ValidationError)

	clean, size = _clean(data)
	folder = thumbnails.thumb_dir(name)
	os.makedirs(folder, exist_ok=True)
	_write(os.path.join(folder, IMAGE), clean)

	settings = {"image": IMAGE, "width": size[0], "height": size[1], "stamp": str(time.time_ns())}
	_save(name, settings)
	return settings


def set_route(name: str, path: str) -> dict:
	"""Capture `path` for the card in place of `/`, and drop any upload. The next capture takes it."""
	if not isinstance(path, str) or not ROUTE.match(path) or "//" in path or len(path) > 200:
		frappe.throw(
			_("route must be a static page path such as /cover, with no :param or *."),
			frappe.ValidationError,
		)

	_drop_image(name)
	settings = {"route": path}
	_save(name, settings)
	thumbnails.request_refresh(name)
	return settings


def clear(name: str) -> None:
	"""Back to the automatic picture of `/`, from an upload or a page alike.

	The pictures a route cover captured are of that route, so they go too: the
	card shows its placeholder until the background capture of `/` lands,
	rather than the old cover under a "Cover removed" toast.
	"""
	_drop_image(name)
	try:
		os.remove(os.path.join(thumbnails.thumb_dir(name), SETTINGS))
	except FileNotFoundError:
		pass

	if thumbnails.meta(name).get("route"):
		thumbnails.forget_pictures(name)

	thumbnails.request_refresh(name)


def read_image(name: str) -> bytes | None:
	"""The uploaded cover's bytes, or None when the cover is not an upload."""
	if not get(name).get("image"):
		return None

	try:
		with open(os.path.join(thumbnails.thumb_dir(name), IMAGE), "rb") as handle:
			return handle.read()
	except OSError:
		return None


def _clean(data: bytes) -> tuple[bytes, tuple[int, int]]:
	"""Re-encode an accepted picture as `IMAGE`. Returns its bytes and size."""
	from PIL import Image, ImageOps

	try:
		with Image.open(io.BytesIO(data)) as image:
			if image.format not in ACCEPTED:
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

	picture.thumbnail((MAX_SIDE, MAX_SIDE))
	# A JPEG has no transparency, so it is laid on white, the light card's own surface.
	rgba = picture.convert("RGBA")
	flat = Image.new("RGB", rgba.size, (255, 255, 255))
	flat.paste(rgba, mask=rgba.getchannel("A"))

	out = io.BytesIO()
	# No `exif`, `icc_profile` or comment: Pillow writes only what it is handed.
	flat.save(out, "JPEG", quality=QUALITY, subsampling=0, optimize=True)
	return out.getvalue(), flat.size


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


def _drop_image(name: str) -> None:
	try:
		os.remove(os.path.join(thumbnails.thumb_dir(name), IMAGE))
	except FileNotFoundError:
		pass
