# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Prepared pages: a Prototype that opens without the compiler and the styles engine.

A visitor's browser downloads both and runs them over the source, every time,
and gets the same answer every time. So Sketch asks for that answer once
(`prepare`), keeps it, and sends it with the page. `runtime/prepared/` is the
browser's half: what makes the recording and what reads it.

Off unless the site config holds `"prepared_pages": 1`. The command that makes
recordings (`sketch/prepare_command.py`) works either way. The setting decides
only whether a page is served with one.

A recording is used for exactly what it was made from: the files as they go to
the page, the Pin and the build of its Runtime (`fingerprint`). Anything else
is today's page. A stored file that is wrong is that too, and a log line. The
page checks the files once more itself (`runtime/prepared/recording.js`).

Nobody is asked to trust a recording. It is made by Sketch's own page, which
never runs the Prototype, and what it holds is code only that Prototype's
sandboxed frame runs.

They live in `private/files/sketch-prepared/<name>/`, outside the source tree
for the reasons `sketch/thumbnails.py` gives, and no URL reaches them.
"""

import hashlib
import os
import re
import shutil
import tempfile

import frappe
from frappe.query_builder.functions import Max
from frappe.utils import cint

#: `private/files/sketch-prepared`, under the site path.
ROOT = ("private", "files", "sketch-prepared")

#: The one file in a Prototype's folder: a line with the fingerprint and the hash of the rest, then the text as it goes
#: into the page. One file, so it can never be half old and half new, and an open is one read with nothing to parse.
FILE = "recording"

#: The two documents a Runtime's build writes beside viewer.html (runtime/prepared/make-documents.mjs): the
#: Prototype's page with a recording, and the page one is made in.
PAGE = "prepared.html"
MAKER = "prepare.html"

#: The literal `PAGE` carries once, where the recording goes.
SLOT = "SKETCH_PREPARED"

#: The largest recording kept, in bytes. It goes out with every open, because the page itself is never cached. A
#: recording saves a first visit about 600 KB of compressed downloads, and compresses about eight times, so past this
#: one it costs more than it saves. Of 308 real Prototypes the largest came to 6.2 MB and the middle one to 0.6 MB.
MAX_BYTES = 8_000_000


class NotPrepared(Exception):
	"""Why this Prototype has no recording, in words for the person who asked for one."""


def is_on() -> bool:
	"""Whether this site serves prepared pages. Only 1 turns them on."""
	return cint(frappe.conf.get("prepared_pages")) == 1


def folder(name: str) -> str:
	"""Absolute path to sites/<site>/private/files/sketch-prepared/<name>. Does not create it."""
	if not name or "/" in name or "\\" in name or name in (".", ".."):
		frappe.throw(frappe._("Invalid prototype id"), frappe.ValidationError)

	return os.path.abspath(frappe.get_site_path(*ROOT, name))


def fingerprint(pin: str, files: dict) -> str:
	"""What a recording is of: these files, in this order, on this build of this Runtime.

	`files` is the page's own (`viewer.frame_payload`), not the tree on disk, so whatever Sketch puts in on the way
	counts too. Raises when the Runtime has no build stamp: nothing can be said about such a build.
	"""
	from sketch import viewer

	with open(viewer.runtime_html_path(pin, ".build-stamp"), encoding="utf-8") as handle:
		parts = [pin, handle.read()]
	for path, source in files.items():
		parts += [path, source]

	digest = hashlib.sha256()
	for part in parts:
		data = part.encode("utf-8", "surrogatepass")
		# The length, so a file's end and the next one's name cannot trade places.
		digest.update(b"%d:" % len(data) + data)
	return digest.hexdigest()


def document(doc, files: dict) -> str | None:
	"""The prepared page for the shell's frame with its recording filled in, or None for today's page.

	Never raises: a reader must not meet an error for something that only makes the page faster.
	"""
	from sketch import viewer

	if not is_on():
		return None

	try:
		text = text_for(doc.name, doc.pin, files)
		if text is None:
			return None

		with open(viewer.runtime_html_path(doc.pin, PAGE), encoding="utf-8") as handle:
			page = handle.read()
		if page.count(SLOT) != 1 or page.count(viewer.SLOT) != 1:
			raise ValueError(f"{PAGE} of {doc.pin} does not have its two slots")
		return page.replace(SLOT, text)
	except Exception:
		log(f"{doc.name} opened today's way", exc_info=True)
		return None


def text_for(name: str, pin: str, files: dict) -> str | None:
	"""The recording of these files, ready for the page. None when there is none that fits them."""
	try:
		with open(os.path.join(folder(name), FILE), "rb") as handle:
			head, _, text = handle.read().partition(b"\n")
	except FileNotFoundError:
		# Most Prototypes: nobody prepared this one.
		return None

	made_from, _, checksum = head.decode("ascii", "replace").partition(" ")
	if checksum != hashlib.sha256(text).hexdigest():
		log(f"the recording of {name} is damaged")
		return None
	if made_from != fingerprint(pin, files):
		# Changed since it was prepared. Not a log line: it would be one for every open until somebody prepares it again.
		return None
	return text.decode("utf-8")


def prepare(name: str) -> int:
	"""Make this Prototype's recording and keep it. Returns its size in bytes, or raises `NotPrepared`.

	Asks sketch-checkd's browser, so it takes seconds. A Prototype that cannot be prepared loses nothing: a recording
	it had stays, and is used only if it still fits.
	"""
	from sketch import checkd, viewer

	doc = frappe.get_doc("Sketch Prototype", name)
	path = viewer.runtime_html_path(doc.pin, MAKER)
	if not path or not os.path.isfile(path):
		raise NotPrepared(
			f"the Runtime for {doc.pin} is not built, or older than prepared pages: build it again"
		)

	try:
		answer = checkd.post(
			"prepare", {"url": checkd.viewer_url(doc) + "&prepare=1", "host": frappe.local.site}
		)
	except frappe.ValidationError as error:
		raise NotPrepared(str(error)) from error

	if isinstance(answer, dict) and answer.get("skipped"):
		raise NotPrepared(str(answer["skipped"])[:300])
	if not is_answer(answer):
		raise NotPrepared("the check service sent something that is not a recording")

	try:
		text = viewer.to_json(answer["recording"]).encode("utf-8")
	except UnicodeEncodeError as error:
		raise NotPrepared("a file holds half a character") from error
	if len(text) > MAX_BYTES:
		raise NotPrepared(
			f"its recording is {len(text) / 1e6:.1f} MB, and the most kept is {MAX_BYTES / 1e6:.0f} MB"
		)

	store(name, answer["made_from"], text)
	return len(text)


def store(name: str, made_from: str, text: bytes) -> None:
	"""Write the recording whole, then move it into place, each writer from a file of its own."""
	from sketch import prototype_files

	if not os.path.isdir(prototype_files.prototype_dir(name)):
		# Deleted while the browser was at work. `on_trash` has been here already.
		raise NotPrepared("it has no files")

	target = folder(name)
	os.makedirs(target, exist_ok=True)
	handle, partial = tempfile.mkstemp(dir=target)
	try:
		with os.fdopen(handle, "wb") as file:
			file.write(f"{made_from} {hashlib.sha256(text).hexdigest()}\n".encode("ascii") + text)
		os.replace(partial, os.path.join(target, FILE))
	except BaseException:
		os.unlink(partial)
		raise


def forget(name: str) -> None:
	"""Delete the recording of a Prototype. Called from `on_trash` and by `--forget`."""
	shutil.rmtree(folder(name), ignore_errors=True)


def recent(count: int) -> list[str]:
	"""The Prototypes a person opened most lately, newest first. The agent's own checks are not opens."""
	from sketch import events

	event = frappe.qb.DocType("Sketch Event")
	prototype = frappe.qb.DocType("Sketch Prototype")
	return (
		frappe.qb.from_(event)
		.join(prototype)
		.on(prototype.name == event.prototype)
		.select(prototype.name)
		.where((event.event == events.VIEWER_OPEN) & (event.detail != "check"))
		.groupby(prototype.name)
		.orderby(Max(event.creation), order=frappe.qb.desc)
		.limit(count)
		.run(pluck=True)
	)


def is_answer(answer) -> bool:
	"""Whether sketch-checkd's answer has the shape `runtime/prepared/recorder.js` gives it.

	A wrong one would only break its own page, but it would break it for every visitor.
	"""
	if not isinstance(answer, dict) or not isinstance(answer.get("recording"), dict):
		return False

	recording = answer["recording"]
	files, words, rules = (recording.get(key) for key in ("files", "words", "rules"))
	return (
		re.fullmatch(r"[0-9a-f]{64}", str(answer.get("made_from"))) is not None
		and recording.keys() == {"files", "words", "rules"}
		and isinstance(files, dict)
		and all(is_file(file) for file in files.values())
		and isinstance(words, list)
		and all(isinstance(word, str) for word in words)
		and isinstance(rules, list)
		and all(is_rule(rule) for rule in rules)
	)


def is_file(file) -> bool:
	"""One file's entry: the hash of its source, and what the compiler said about it."""
	return (
		isinstance(file, dict)
		and isinstance(file.get("source"), str)
		and all(
			isinstance(file.get(step), dict)
			and isinstance(file[step].get("code"), str)
			and isinstance(file[step].get("errors"), list)
			for step in ("compiled", "module")
		)
	)


def is_rule(rule) -> bool:
	"""One rule of the sheet: its class, its CSS, and 1 when it is equal to the one before."""
	return (
		isinstance(rule, list)
		and len(rule) in (2, 3)
		and (rule[0] is None or isinstance(rule[0], str))
		and isinstance(rule[1], str)
		and rule[2:] in ([], [1])
	)


def log(message: str, **kwargs) -> None:
	"""One line in sketch.prepared.log. An error, because a production site writes nothing below one."""
	frappe.logger("sketch.prepared").error(message, **kwargs)
