# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Pictures an agent sends from its own disk, held until a page or `upload_asset` takes them in.

An agent types every byte of a tool call, so a screenshot as base64 costs it minutes. `offer` gives it
addresses instead, and it sends each file there with one `curl`. The address is the credential: 32 random
characters, made for one signed-in person, good for one picture and for HELD_SECONDS. All it can do is put
a picture down. Only that person's own tool calls can take it from there (`take`), under the same rules
for a tree as every other write.

What arrives is decoded and drawn again as WebP, so what is kept is pixels Sketch wrote itself, at a size
a page can carry, and never the file that was sent.
"""

import base64
import io
import json
from contextlib import contextmanager

import frappe
from frappe.concurrency_limiter import concurrent_limit
from PIL import Image, ImageCms, ImageOps
from werkzeug.wrappers import Response

from sketch import assets, throttle
from sketch.guest import guest_method

HELD_SECONDS = 30 * 60

#: The most one call may ask for, and one person and the whole site in each HELD_SECONDS. What is held is in
#: Redis, which sessions and background jobs need too, so many accounts together must not fill it.
MAX_AT_ONCE = 8
MAX_HELD = 20
MAX_HELD_BY_SITE = 200

#: How often one address may be tried, so a file that was refused can be sent again.
MAX_TRIES = 5

MAX_SENT_BYTES = 10_000_000
MAX_PIXELS = 20_000_000

#: Drawing one takes up to 700 MB for a moment, whatever the file weighs. The rest wait their turn.
MAX_DRAWN_AT_ONCE = 1

#: A JPEG may go over its picture again and again, at 36 bytes each time. A real one does it about 10 times.
MAX_SCANS = 100
SCAN = b"\xff\xda"
JPEG_END = b"\xff\xd9"

#: A display's profile is under 4 KB. A larger one is not worth reading.
MAX_PROFILE_BYTES = 16_000

#: Longer than drawing one can take. A server that dies half way leaves its address shut for this long.
LOCK_SECONDS = 120

#: Wide enough to stay sharp when a page shows only a part of it.
MAX_WIDTH = 2400
MAX_HEIGHT = 8000

#: One you can see through takes twice the memory to write.
MAX_CLEAR_HEIGHT = 4000

#: How often one is made a quarter smaller before it is refused. The last is under a fifth as wide.
MAX_SHRINKS = 6

FORMATS = ("PNG", "JPEG", "WEBP")
KEPT_AS = "image/webp"


class Refused(Exception):
	"""A picture that is not taken, with what to tell the agent."""


# ------------------------------------------------------------------- addresses


def offer(count: int) -> list[str]:
	"""`count` new ids for the session user, each good for one picture."""
	user = frappe.session.user
	ids = []
	for _i in range(count):
		if not throttle.allow_client("pictures", user, MAX_HELD, MAX_HELD_BY_SITE, HELD_SECONDS):
			frappe.throw(frappe._("Too many pictures at once. Try again in half an hour."))
		held = frappe.generate_hash(length=32)
		frappe.cache().set_value(_owner_key(held), user, expires_in_sec=HELD_SECONDS)
		ids.append(held)
	return ids


def address(held: str) -> str:
	from sketch import api

	return f"{api._public_base()}/api/method/sketch.pictures.receive?id={held}"


def _owner_key(held: str) -> str:
	return f"sketch-picture-for|{held}"


def _bytes_key(held: str) -> str:
	return f"sketch-picture|{held}"


# --------------------------------------------------------------------- sending


@guest_method("PUT", "POST")
def receive(id: str = "") -> Response:
	"""Take one picture as the request's body. The id is what lets it in, so there is no session to have."""
	try:
		width, height = _receive(id, frappe.request.get_data())
	except Refused as e:
		return _answer(400, {"error": str(e)})
	except frappe.ServiceUnavailableError:
		return _answer(503, {"error": "Busy with other pictures. Send it again in a few seconds."})
	return _answer(200, {"id": id, "width": width, "height": height})


def _receive(held: str, raw: bytes) -> tuple[int, int]:
	owner = frappe.cache().get_value(_owner_key(held), expires=True) if isinstance(held, str) else None
	if not owner or not frappe.db.get_value("User", owner, "enabled"):
		raise Refused("This address is not valid any more. Call picture_links for a new one.")
	if not throttle.allow(f"picture-tries|{held}", MAX_TRIES, HELD_SECONDS):
		raise Refused("Too many tries. Call picture_links for a new address.")

	with _alone(held):
		if frappe.cache().get_value(_bytes_key(held), expires=True):
			raise Refused("This address already has its picture. Call picture_links for another one.")
		data, size = redraw(raw)
		frappe.cache().set_value(
			_bytes_key(held), base64.b64encode(data).decode("ascii"), expires_in_sec=HELD_SECONDS
		)
	return size


@contextmanager
def _alone(held: str):
	"""One upload at a time to one address. Two at once would both find it empty, and the last would win."""
	cache = frappe.cache()
	lock = cache.make_key(f"sketch-picture-lock|{held}")
	if not cache.set(lock, 1, nx=True, ex=LOCK_SECONDS):
		raise Refused("A picture is on its way to this address already.")
	try:
		yield
	finally:
		cache.delete(lock)


def _answer(status: int, body: dict) -> Response:
	return Response(json.dumps(body) + "\n", status=status, mimetype="application/json")


@concurrent_limit(limit=MAX_DRAWN_AT_ONCE)
def redraw(raw: bytes) -> tuple[bytes, tuple[int, int]]:
	"""The picture as WebP, small enough for a tree, and its size in pixels.

	Its colour profile goes with everything else the file says: it is the sender's bytes. The colours are
	turned into the web's own first, so a screenshot of a Mac looks as it did there.
	"""
	if not raw:
		raise Refused("No picture arrived. Send the file itself as the body: curl -T <file> <address>")
	if len(raw) > MAX_SENT_BYTES:
		raise Refused(f"A picture may hold at most {MAX_SENT_BYTES // 1_000_000} MB.")

	try:
		with Image.open(io.BytesIO(raw), formats=FORMATS) as image:
			# The header alone says how large it will be, before anything is decoded.
			if image.width * image.height > MAX_PIXELS:
				raise Refused(f"A picture may hold at most {MAX_PIXELS // 1_000_000} million pixels.")
			if image.format in ("JPEG", "MPO") and raw.count(SCAN) > MAX_SCANS:
				raise Refused("That JPEG is built in too many layers. Save it again, or send a PNG.")
			if _is_cut_off(raw, image.format):
				raise Refused("Only a part of that picture arrived. Send it again.")
			profile = image.info.get("icc_profile")
			drawn = ImageOps.exif_transpose(image)
			drawn = drawn.convert("RGBA" if drawn.has_transparency_data else "RGB")
	except Refused:
		raise
	except Exception:
		# Pillow answers a broken file with whatever its parser hit: OSError, ValueError, SyntaxError, struct.error.
		raise Refused("That is not a PNG, JPEG or WebP picture.") from None

	# A Mac's screenshot says it can be seen through, and nowhere can.
	if drawn.mode == "RGBA" and drawn.getchannel("A").getextrema()[0] == 255:
		drawn = drawn.convert("RGB")
	tallest = MAX_CLEAR_HEIGHT if drawn.mode == "RGBA" else MAX_HEIGHT
	drawn.thumbnail((MAX_WIDTH, tallest), Image.Resampling.LANCZOS)
	drawn = _web_colours(drawn, profile)
	for _i in range(MAX_SHRINKS + 1):
		for quality in (90, 75):
			out = io.BytesIO()
			# Pillow writes the profile it opened the picture with, unless it is told there is none.
			drawn.save(out, "WEBP", quality=quality, icc_profile=None, exif=b"", xmp=b"")
			if out.tell() <= assets.MAX_ASSET_BYTES:
				return out.getvalue(), drawn.size
		drawn = drawn.resize((max(1, drawn.width * 3 // 4), max(1, drawn.height * 3 // 4)))
	raise Refused("That picture cannot be made small enough. Send a part of it.")


def _is_cut_off(raw: bytes, kind: str) -> bool:
	"""Whether the file stops before its own end.

	Pillow refuses such a file only until something imports `frappe.utils.image`, which lets half pictures
	through for the whole process. WebP is refused either way.
	"""
	if kind == "PNG":
		return b"IEND" not in raw
	if kind in ("JPEG", "MPO"):
		return raw.find(JPEG_END, max(raw.find(SCAN), 0)) == -1
	return False


def _web_colours(drawn: Image.Image, profile: bytes | None) -> Image.Image:
	"""The picture in sRGB. As it is when its profile is broken, or of another kind of picture."""
	if not profile or len(profile) > MAX_PROFILE_BYTES:
		return drawn
	try:
		return ImageCms.profileToProfile(
			drawn, io.BytesIO(profile), ImageCms.createProfile("sRGB"), outputMode=drawn.mode
		)
	except (ImageCms.PyCMSError, OSError, ValueError):
		return drawn


# --------------------------------------------------------------------- taking


def take(held: str) -> str:
	"""The JavaScript module of a picture the session user's agent sent. It stays held until `drop`, so a call that failed can run again."""
	cache = frappe.cache()
	if cache.get_value(_owner_key(held), expires=True) != frappe.session.user:
		frappe.throw(
			frappe._("No picture has the id {0}. Call picture_links and send it again.").format(held)
		)
	data = cache.get_value(_bytes_key(held), expires=True)
	if not data:
		frappe.throw(
			frappe._("The picture {0} has not been sent yet. Run its curl command first.").format(held)
		)
	return assets.image_module(data, KEPT_AS)


def drop(ids: list[str]) -> None:
	"""Let go of pictures that are in a tree now, so they do not sit in Redis until they expire."""
	for held in ids:
		frappe.cache().delete_value([_owner_key(held), _bytes_key(held)])
