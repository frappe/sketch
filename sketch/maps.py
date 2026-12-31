# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The map of a Prototype: its screens, how they lead to each other, and the flows through them.

Nobody draws it. sketch-checkd opens the Prototype in its own browser and the
Runtime's recorder (`runtime/record`) walks the routes, plays the flows and
brings back a list and pictures (`checkd/record-lib.mjs`). This module keeps
the last recording and says when a new one is due. It is `sketch/thumbnails.py`
for a whole Prototype: private files, one background job at a time, and a
reader never waits for a browser.

Where it lives. `private/files/sketch-maps/<name>/<stamp>/`: `map.json`, the
pictures, the elements on each (`elements.gz`), so a comment or a note can be on
one, and the stills they are of in a few compressed bundles. `meta.json`
beside the folders names the current one. A recording is written to a folder of
its own and `meta.json` is moved into place last, so a reader sees the whole old
map or the whole new one. The map before it stays for an hour or so, because a page
that is open still asks for its pictures. `trim` then deletes it, and the whole map
once nobody has opened it for `KEPT_FRESH`: the next visit records a new one.

It is made in two parts. The screens and flows are stored and shown first,
`pending`; the options of its `<Variants>` and its demo states follow in a job
of their own (`sketch/map_views.py`) and replace it with the whole map.

What it holds is data from a page that ran a stranger's code, and comes through
`sketch/map_recording.py` first. Nothing here is reachable over HTTP but
through `sketch/map_file.py`, which runs the Viewer's access ladder.
"""

import json
import os
import re
import shutil
import time
from collections.abc import Callable

import frappe

from sketch import map_recording, prototype_files

#: `private/files/sketch-maps`, under the site path.
ROOT = ("private", "files", "sketch-maps")

META = "meta.json"
MAP = "map.json"
#: What is on each picture of the recording (`map_recording.pack_lists`).
LISTS = "elements.gz"
#: What the second part of a recording needs from the first. It is never served (`file_path`).
PLAN = "plan.json"
#: Empty. Its mtime is when somebody last opened the map. A file of its own, so a reader never writes `meta.json`
#: while a recording does.
OPENED = "opened"

#: The most recordings one account may queue in a window. One takes checkd's recording lane for a minute or more.
RECORDINGS_PER_ACCOUNT = 12
RECORDING_WINDOW = 600

#: Everybody who only looks counts as one account, whoever owns the Prototypes. Else a guest who walks the feed and opens
#: every map would fill checkd's one lane, and use up the owners' share.
VISITORS = "visitors"

#: The longest an account's own recording keeps its next one waiting, in seconds: what one job takes at most.
ONE_AT_A_TIME = 1200

#: How long a recording that failed is not tried again by itself. It may have been the server and not the Prototype.
FAILED_FOR = 24 * 3600

#: How long a map that lacks screens, flows or pictures, because the server was too busy to get to them all, counts as
#: up to date.
UNFINISHED_FOR = 3600

#: How long after somebody opened a map it is kept, and kept up to date by every commit.
KEPT_FRESH = 30 * 24 * 3600

#: How long the map before the current one stays, for a page that is open and still shows it.
REPLACED_FOR = 3600

MAX_PLAN = 3_000_000
STAMP = re.compile(r"\d{10,20}")


# -------------------------------------------------------------- on the disk


def map_dir(name: str) -> str:
	"""Absolute path to sites/<site>/private/files/sketch-maps/<name>. Does not create it."""
	if not name or "/" in name or "\\" in name or name in (".", ".."):
		frappe.throw(frappe._("Invalid prototype id"), frappe.ValidationError)

	return os.path.abspath(frappe.get_site_path(*ROOT, name))


def meta(name: str) -> dict:
	"""The sidecar, `{}` when there is none.

	`stamp` names the folder of the current map and `rev` the tree it shows.
	`failed` is the tree the last recording failed on, with `error` for the
	reader, and `failed_by` and `failed_at` say which recorder and when.
	`unfinished` is when a map the time ran out on was made, 0 for a whole one.
	`pending` says that its options and states are still to come.
	"""
	try:
		with open(os.path.join(map_dir(name), META), encoding="utf-8") as handle:
			loaded = json.load(handle)
	except (OSError, ValueError):
		return {}

	return loaded if isinstance(loaded, dict) else {}


def _save_meta(name: str, **changes) -> None:
	folder = map_dir(name)
	os.makedirs(folder, exist_ok=True)
	path = os.path.join(folder, META)
	partial = f"{path}.{frappe.generate_hash(length=8)}.part"
	with open(partial, "w", encoding="utf-8") as handle:
		json.dump({**meta(name), **changes}, handle)
	os.replace(partial, path)


def last_opened(name: str) -> float:
	"""When somebody last opened the map, in unix seconds. 0 for never."""
	try:
		return os.path.getmtime(os.path.join(map_dir(name), OPENED))
	except OSError:
		return 0


def _note_opened(name: str) -> None:
	os.makedirs(map_dir(name), exist_ok=True)
	path = os.path.join(map_dir(name), OPENED)
	with open(path, "a"):
		os.utime(path)


def file_path(name: str, stamp: str, filename: str) -> str | None:
	"""Absolute path of one file of one recording, or None when it is not a name this module writes."""
	stem, dot, kind = filename.partition(".")
	known = (
		filename in (MAP, LISTS)
		or (dot and kind == "webp" and map_recording.PICTURE.fullmatch(stem))
		or (dot and kind == "br" and map_recording.COPIES.fullmatch(stem))
	)
	if not known or not STAMP.fullmatch(stamp):
		return None

	return os.path.join(map_dir(name), stamp, filename)


def forget(name: str) -> None:
	"""Delete the map of a Prototype: with the Prototype itself, or because nobody may see it any more (`more_may_look`)."""
	shutil.rmtree(map_dir(name), ignore_errors=True)


def trim() -> None:
	"""Delete the maps nobody has opened for `KEPT_FRESH`, and of the others all but the current one. Runs every hour.

	A map is recorded before anybody opens it when the agent wrote flows, so the
	days count from the recording too.
	"""
	root = os.path.abspath(frappe.get_site_path(*ROOT))
	for name in os.listdir(root) if os.path.isdir(root) else ():
		try:
			_trim(name)
		except Exception:
			frappe.logger("sketch").error(f"map not trimmed for {name}", exc_info=True)


def _trim(name: str) -> None:
	from sketch import map_views

	if recording(name) or map_views.recording(name):
		# It may take pictures over from the maps there are (`map_views.carried`).
		return

	stamp = meta(name).get("stamp") or ""
	recorded = int(stamp or 0) / 1e9
	if time.time() - max(last_opened(name), recorded) > KEPT_FRESH:
		forget(name)
	elif time.time() - recorded > REPLACED_FOR:
		_drop(name, lambda entry: entry != stamp)


def store(name: str, answer: dict, rev: str, had: dict[str, str | bytes] | None = None) -> str:
	"""Keep a recording as the current map of a Prototype. Returns its stamp, or "" when it shows nothing.

	`rev` is the tree the recording was made of, read before it started, so a
	file written meanwhile leaves the map stale (as in `thumbnails.store`).
	`had` is the files of an earlier recording this one still shows (`map_views.stored_files`).
	"""
	from sketch import map_views

	files = {**map_recording.pictures(answer.get("files")), **(had or {})}
	recording = map_recording.clean(answer.get("map") if isinstance(answer.get("map"), dict) else {}, files)
	if not recording["screens"]:
		return ""

	if recording.get("pending"):
		files |= map_views.carried(name, recording, files)
		recording = map_recording.clean(recording, files)
	plan = json.dumps(answer.get("plan")) if recording.get("pending") else ""
	if len(plan) > MAX_PLAN:
		recording, plan = map_recording.clean({**recording, "pending": False, "unfinished": True}, files), ""

	stamp = str(time.time_ns())
	folder = os.path.join(map_dir(name), stamp)
	os.makedirs(folder)
	try:
		kept = {key: files[key] for key in map_recording.used(recording) & files.keys()}
		lists = {key: kept.pop(key) for key in list(kept) if map_recording.ELEMENTS.fullmatch(key)}
		for key, picture in kept.items():
			_keep(picture, os.path.join(folder, map_recording.file_name(key)))
		if lists:
			_keep(map_recording.pack_lists(lists), os.path.join(folder, LISTS))
		with open(os.path.join(folder, MAP), "w", encoding="utf-8") as handle:
			json.dump(recording, handle, ensure_ascii=False, separators=(",", ":"))
		if plan:
			with open(os.path.join(folder, PLAN), "w", encoding="utf-8") as handle:
				handle.write(plan)
	except Exception:
		shutil.rmtree(folder, ignore_errors=True)
		raise

	stored = meta(name)
	if stored.get("recorder") != map_recording.RECORDER:
		# Kept in another way, and many times as large. A page that shows it asks for this one within seconds.
		stored = {}
	before = stored.get("stamp")
	unfinished = int(time.time()) if answer["map"].get("unfinished") is True else 0
	_save_meta(
		name,
		stamp=stamp,
		before=before,
		rev=rev,
		recorder=map_recording.RECORDER,
		pending=bool(plan),
		unfinished=unfinished,
		failed="",
		error="",
	)
	# A page may still show the map before the one that was pending. Those who only just came see nothing of before.
	kept = (stamp, before, stored.get("before") if stored.get("pending") else None)
	if _just_opened_up(name):
		kept = (stamp,)
	_drop(name, lambda entry: entry not in kept)
	if _from_before_opening_up(name, rev):
		forget(name)
		return ""
	return stamp


def _keep(picture: bytes | str, path: str) -> None:
	"""Write one picture, or give the file of one that is there already a second name."""
	if isinstance(picture, str):
		os.link(picture, path)
		return

	with open(path, "wb") as handle:
		handle.write(picture)


# ------------------------------------------------------------ when it is due


def revision(name: str) -> str:
	"""The tree and the Pin, without the count of cleared annotations: those are not drawn on the map."""
	return re.sub(r":a\d+$", "", prototype_files.revision(name))


def has_flows(name: str) -> bool:
	"""True when the Prototype has flows its agent wrote (`src/flows/*.ts`)."""
	return os.path.isdir(os.path.join(prototype_files.prototype_dir(name), "src", "flows"))


def job_id(name: str) -> str:
	return f"sketch-map-{name}"


def _busy_key(name: str) -> str:
	return f"sketch-map-busy|{name}"


def _again_key(name: str) -> str:
	return f"sketch-map-again|{name}"


def _opened_up_key(name: str) -> str:
	return f"sketch-map-opened-up|{name}"


def _owner_key(owner: str) -> str:
	return f"sketch-map-owner|{owner}"


def recording(name: str) -> bool:
	"""True while a recording is queued or running. False when Redis cannot say."""
	from frappe.utils.background_jobs import is_job_enqueued

	try:
		return is_job_enqueued(job_id(name)) or bool(frappe.cache().exists(_busy_key(name)))
	except Exception:
		return False


def state(name: str) -> dict:
	"""What a page needs to know: `state`, `stamp`, `recording` and `error`.

	`recording` is true with "fresh" while the map on show has its screens and
	flows, and its options and states are still being drawn.

	"fresh" and "stale" have a map to show (`stamp`). "missing" has none yet.
	"failed" could not be recorded as the tree is now, and may still have an
	older map to show.
	"""
	from sketch import map_views

	stored = meta(name)
	current = revision(name)
	stamp = stored.get("stamp") or ""
	if not (stamp and os.path.isfile(os.path.join(map_dir(name), stamp, MAP))):
		stamp = ""
	since = stored.get("unfinished") or 0
	whole = not since or time.time() - since < UNFINISHED_FOR
	# The rest of it is on its way, or was and got lost.
	more = bool(stamp and stored.get("pending"))
	coming = more and map_views.recording(name)
	if (
		stamp
		and whole
		and stored.get("rev") == current
		and stored.get("recorder") == map_recording.RECORDER
		and more == coming
	):
		status = "fresh"
	elif current and _still_failed(stored, current):
		status = "failed"
	else:
		status = "stale" if stamp else "missing"
	return {
		"state": status,
		"stamp": stamp,
		"recording": coming if status == "fresh" else recording(name),
		"error": stored.get("error", "") if status == "failed" else "",
	}


def _still_failed(stored: dict, current: str) -> bool:
	return (
		stored.get("failed") == current
		and stored.get("failed_by") == map_recording.RECORDER
		and time.time() - (stored.get("failed_at") or 0) < FAILED_FOR
	)


def record(name: str) -> str:
	"""Record this Prototype's map now. The body of the background job. Returns the stamp, or ""."""
	if not frappe.db.exists("Sketch Prototype", name):
		return ""

	doc = frappe.get_doc("Sketch Prototype", name)
	cache = frappe.cache()
	try:
		cache.delete_value(_again_key(name))
		stamp = _record(doc)
		if cache.get_value(_again_key(name)):
			# Committed while the browser was still on the tree before. Once: the next commit asks for itself.
			stamp = _record(doc) or stamp
	finally:
		cache.delete_value(_opened_up_key(name))
		for account in (doc.owner, VISITORS):
			if cache.get_value(_owner_key(account)) == name:
				cache.delete_value(_owner_key(account))
	return stamp


def _record(doc) -> str:
	from sketch import checkd, map_views

	name = doc.name
	# Read before the recording, never after. See `store`.
	rev = revision(name)
	if not rev:
		return ""

	answer = checkd.record(doc)
	if answer.get("status") == "busy":
		# Not this Prototype's fault. A page that waits asks again in a moment.
		frappe.cache().set_value(_busy_key(name), 1, expires_in_sec=20)
		return ""

	if not os.path.isdir(prototype_files.prototype_dir(name)):
		# Deleted meanwhile, its map with it. The database still answers from when this job began.
		return ""
	if _from_before_opening_up(name, rev):
		return ""

	try:
		stamp = store(name, answer, rev) if answer.get("status") == "ok" else ""
	except Exception:
		frappe.logger("sketch").error(f"map not stored for {name}", exc_info=True)
		answer, stamp = {"errors": [{"message": frappe._("The map was made and could not be saved.")}]}, ""
	if not stamp:
		# Remembered with the tree it failed on, so a tree that does not open is not tried again by every reader.
		_save_meta(
			name,
			failed=rev,
			failed_by=map_recording.RECORDER,
			failed_at=int(time.time()),
			error=failure(answer),
		)
	elif meta(name).get("pending"):
		map_views.queue(name)
	return stamp


def failure(answer: dict) -> str:
	"""Why there is no map, for the person reading, who may be a guest. The Prototype's own error when it has one."""
	first = next((e for e in map_recording.dicts(answer.get("errors"), 5) if e.get("message")), None)
	if first and first.get("kind") == "checkd":
		# Playwright's words: "page.goto: … at http://127.0.0.1:8000/…?sig=…", then its call log or a stack.
		said = re.sub(r"^\w+\.\w+: ", "", str(first["message"]).split("\n")[0])
		first = None if "://" in said else {"message": said}
	if not first:
		return frappe._("No screen of this prototype could be opened.")

	place = map_recording.text(first.get("file"), 200)
	return (
		f"{place}: {map_recording.text(first['message'], 300)}"
		if place
		else map_recording.text(first["message"], 300)
	)


def request_refresh(name: str, *, after_commit: bool = True, visitor: bool = False) -> bool:
	"""Ask for a recording in the background, at most one per Prototype at a time. Never raises.

	True when one is on its way, False when the account has used up its share
	or nothing could be queued. An account has one at a time: while another
	Prototype of its owner is recorded this answers True and queues nothing,
	and the page that waits asks again.

	`after_commit=False` is for a page load, which Frappe never commits.
	`visitor` is somebody who may only look: the account it counts for is `VISITORS`.
	"""
	account = VISITORS if visitor else frappe.db.get_value("Sketch Prototype", name, "owner")
	cache = frappe.cache()
	try:
		# Whether the account's line is free and taking it are one step: visitors come at the same moment. What is asked in
		# there is asked of Redis (`exists`): `get_value` would answer from earlier in this request.
		with cache.lock(cache.make_key(f"sketch-map-line|{account}"), timeout=30, blocking_timeout=5):
			return _request(name, account, after_commit)
	except Exception:
		frappe.logger("sketch").error(f"map recording not queued for {name}", exc_info=True)
		return False


def _request(name: str, account: str, after_commit: bool) -> bool:
	from sketch import map_views, throttle

	if recording(name):
		return True
	rest = map_views.due(name)
	if rest and map_views.recording(name):
		return True

	other = frappe.cache().get_value(_owner_key(account))
	if other and other != name and (recording(other) or map_views.recording(other)):
		return True

	if not throttle.allow(f"maps|{account}", RECORDINGS_PER_ACCOUNT, RECORDING_WINDOW):
		return False

	frappe.cache().set_value(_owner_key(account), name, expires_in_sec=ONE_AT_A_TIME)
	if rest:
		return map_views.queue(name)

	frappe.enqueue(
		"sketch.maps.record",
		queue="long",
		timeout=ONE_AT_A_TIME,
		name=name,
		job_id=job_id(name),
		deduplicate=True,
		enqueue_after_commit=after_commit,
	)
	return True


def opened(name: str, *, may_refresh: bool) -> dict:
	"""Somebody opened the map. Asks for a recording when one is due, and returns `state`.

	The owner and invited editors get a new recording whenever the tree has
	changed. Anyone else only gets the first one, with its second part when that
	got lost, and the first of a newer recorder, as the one there is may show no
	page sharply. All of them together get one at a time: a stranger must not be
	able to buy browser runs by reading (the rule `api` has for thumbnails).
	"""
	from sketch import map_views

	if time.time() - last_opened(name) > 24 * 3600:
		_note_opened(name)

	now = state(name)
	old = meta(name).get("recorder") != map_recording.RECORDER
	if now["state"] == "missing" or (now["state"] == "stale" and (may_refresh or old or map_views.due(name))):
		now["recording"] = request_refresh(name, after_commit=False, visitor=not may_refresh)
	return now


def more_may_look(name: str) -> None:
	"""More people may see the Prototype now. A map from before its last change goes: it may show what was taken out first.

	So does one whose options and states are still those of the map before it
	(`map_views.carried`), or stayed so as the second part failed, and what a
	recording under way brings of the tree before a change. Of any other map
	only the current one stays: those before it answer to their address too.
	"""
	# Said before looking, as `store` looks for it after storing: then one of the two always sees the other.
	frappe.cache().set_value(_opened_up_key(name), 1, expires_in_sec=ONE_AT_A_TIME)
	frappe.cache().set_value(_again_key(name), 1, expires_in_sec=ONE_AT_A_TIME)
	stored = meta(name)
	if stored and (stored.get("rev") != revision(name) or stored.get("pending") or stored.get("unfinished")):
		forget(name)
	elif stored:
		# A newer one is being written now, and `store` is the one to say which it takes the place of.
		_drop(name, lambda stamp: int(stamp) < int(stored.get("stamp") or 0))


def _drop(name: str, goes: Callable[[str], bool]) -> None:
	"""Delete the recordings `goes` says yes to, by their stamps."""
	for entry in os.listdir(map_dir(name)):
		if STAMP.fullmatch(entry) and goes(entry):
			shutil.rmtree(os.path.join(map_dir(name), entry), ignore_errors=True)


def _just_opened_up(name: str) -> bool:
	return bool(frappe.cache().exists(_opened_up_key(name)))


def _from_before_opening_up(name: str, rev: str) -> bool:
	return rev != revision(name) and _just_opened_up(name)


def changed(name: str) -> None:
	"""The Prototype's files or Pin changed for good (a commit).

	Records again when somebody uses the map, or when the agent wrote flows
	for it: then it is ready before it is first opened.
	"""
	try:
		used = time.time() - last_opened(name) < KEPT_FRESH or has_flows(name)
		if not used or state(name)["state"] == "fresh":
			return
		if recording(name):
			# The one under way is of the tree before this commit. `record` looks here when it is done.
			frappe.cache().set_value(_again_key(name), 1, expires_in_sec=ONE_AT_A_TIME)
			return
		request_refresh(name)
	except Exception:
		frappe.logger("sketch").error(f"map not refreshed for {name}", exc_info=True)


def retry(name: str) -> dict:
	"""Forget that the last recording failed, and try again."""
	_save_meta(name, failed="", error="")
	queued = request_refresh(name, after_commit=False)
	return {**state(name), "recording": queued}
