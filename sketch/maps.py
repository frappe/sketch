# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The map of a Prototype: its screens, how they lead to each other, and the flows through them.

Nobody draws it. sketch-checkd opens the Prototype in its own browser and the
Runtime's recorder (`runtime/record`) walks the routes, plays the flows and
brings back a list and pictures (`checkd/record-lib.mjs`). This module keeps
the last recording and says when a new one is due. It is `sketch/thumbnails.py`
for a whole Prototype: private files, one background job at a time, and a
reader never waits for a browser.

Where it lives. `private/files/sketch-maps/<name>/<stamp>/`: `map.json` and the
pictures, each with a list of the elements on it, so a comment or a note can be
on one. `meta.json` beside the folders names the current one. A recording is
written to a folder of its own and `meta.json` is moved into place last, so a
reader sees the whole old map or the whole new one. The map before it stays
until the next, because a page that is open still asks for its pictures.

It is made in two parts. The screens and flows are stored and shown first,
`pending`; the options of its `<Variants>` and its demo states follow in a job
of their own (`sketch/map_views.py`) and replace it with the whole map.

What it holds is data from a page that ran a stranger's code, so `clean` builds
the map again from what it recognises, and a picture is kept only when it is a
WebP. Nothing here is reachable over HTTP but through `sketch/map_file.py`,
which runs the Viewer's access ladder.
"""

import base64
import json
import os
import re
import shutil
import time

import frappe

from sketch import prototype_files

#: `private/files/sketch-maps`, under the site path.
ROOT = ("private", "files", "sketch-maps")

META = "meta.json"
MAP = "map.json"
#: What the second part of a recording needs from the first. It is never served (`file_path`).
PLAN = "plan.json"
#: Empty. Its mtime is when somebody last opened the map. A file of its own, so a reader never writes `meta.json`
#: while a recording does.
OPENED = "opened"

#: Counted up when the recorder learns to do better, so maps made before are made again when they are next opened.
RECORDER = 7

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

#: How long after somebody opened a map it is kept up to date by every commit.
KEPT_FRESH = 30 * 24 * 3600

MAX_PICTURE = 1_500_000
MAX_PICTURES = 60_000_000
MAX_SCREENS = 300
MAX_FLOWS = 60
MAX_STEPS = 60
MAX_SETS = 200
MAX_OPTIONS = 100
MAX_STATES = 1000
MAX_PLAN = 3_000_000
MAX_ELEMENTS = 500

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,159}")
PICTURE = re.compile(r"\d{1,4}-[sltp]")
ELEMENTS = re.compile(r"\d{1,4}-e")
PLACE = re.compile(r"\d{1,4}(?:\.\d{1,4}){0,59}")
SET_ID = re.compile(r"var:[a-z0-9-]{1,80}")
VIEW = re.compile(r"(?:var|st):[a-z0-9:-]{1,390}")
#: Why there is no picture, for the Canvas to act on (`Reason` in runtime/record/types.ts). `why` is for people.
REASONS = ("no-page", "same")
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
		filename == MAP
		or (dot and kind == "webp" and PICTURE.fullmatch(stem))
		or (dot and kind == "json" and ELEMENTS.fullmatch(stem))
	)
	if not known or not STAMP.fullmatch(stamp):
		return None

	return os.path.join(map_dir(name), stamp, filename)


def forget(name: str) -> None:
	"""Delete the map of a Prototype. Called from `on_trash`."""
	shutil.rmtree(map_dir(name), ignore_errors=True)


# ----------------------------------------------------- what a recording holds


def _text(value, most: int) -> str:
	"""`value` cut to `most`. Half an emoji, which a page can cut a word down to, has no UTF-8 and is dropped."""
	return value[:most].encode("utf-8", "ignore").decode() if isinstance(value, str) else ""


def _whole(value, most: int) -> int | None:
	"""`value` as a whole number from 0 up to `most`, else None. A bool is not one."""
	if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= most:
		return None

	return int(value)


def _dicts(value, most: int) -> list[dict]:
	return [entry for entry in value[:most] if isinstance(entry, dict)] if isinstance(value, list) else []


def _id(value) -> str:
	return value if isinstance(value, str) and ID.fullmatch(value) else ""


def _screens(raw: dict) -> list[dict]:
	screens = {}
	for entry in _dicts(raw.get("screens"), MAX_SCREENS):
		key = _id(entry.get("id"))
		if key and key not in screens:
			screens[key] = {
				"id": key,
				"name": _text(entry.get("name"), 120) or key,
				"route": _text(entry.get("route"), 300),
				"path": _text(entry.get("path"), 500),
				"area": _text(entry.get("area"), 120),
				"parent": _id(entry.get("parent")),
				"linked": entry.get("linked") is True,
				"problem": _text(entry.get("problem"), 300),
			}

	for screen in screens.values():
		if screen["parent"] not in screens or screen["parent"] == screen["id"]:
			screen["parent"] = ""
	return list(screens.values())


def _spot(value) -> dict | None:
	if not isinstance(value, dict):
		return None

	spot = {key: _whole(value.get(key), 4000) for key in ("x", "y", "w", "h", "r")}
	return None if None in spot.values() else spot


def _steps(raw: dict, known: set[str]) -> list[dict]:
	steps = []
	for entry in _dicts(raw.get("steps"), MAX_STEPS):
		screen = _id(entry.get("screen"))
		step = {
			"name": _text(entry.get("name"), 200),
			"label": _text(entry.get("label"), 120),
			"note": _text(entry.get("note"), 500),
			"screen": screen if screen in known else "",
			"path": _text(entry.get("path"), 500),
			"overlay": entry.get("overlay") is True,
			"problem": _text(entry.get("problem"), 500),
		}
		at = _spot(entry.get("at"))
		steps.append({**step, "at": at} if at else step)
	return steps


def _forks(raw: dict, main: int, count: int) -> list[dict]:
	"""The places a flow splits, each path inside the list of steps. One that points outside it is left out."""
	forks = []
	for entry in _dicts(raw.get("forks"), 12):
		after = _whole(entry.get("after"), main - 1)
		if after is None or any(fork["after"] == after for fork in forks):
			continue

		paths = []
		for way in _dicts(entry.get("paths"), 6):
			start, length = _whole(way.get("from"), count), _whole(way.get("count"), count)
			if start is None or length is None or (length and not main <= start <= count - length):
				continue
			path = {"label": _text(way.get("label"), 120), "from": start, "count": length}
			back = _whole(way.get("back"), main - 1)
			paths.append(path if back is None else {**path, "back": back})
		if paths:
			forks.append(
				{
					"after": after,
					"question": _text(entry.get("question"), 200),
					"first": _text(entry.get("first"), 120),
					"paths": paths,
				}
			)
	return forks


def _flows(raw: dict, known: set[str]) -> list[dict]:
	flows = {}
	for entry in _dicts(raw.get("flows"), MAX_FLOWS):
		key = _id(entry.get("id"))
		steps = _steps(entry, known)
		main = _whole(entry.get("main"), len(steps))
		if not key or key in flows or not steps or not main:
			continue
		flows[key] = {
			"id": key,
			"name": _text(entry.get("name"), 160) or key,
			"goal": _text(entry.get("goal"), 300),
			"role": _text(entry.get("role"), 80),
			"source": "written" if entry.get("source") == "written" else "found",
			"main": main,
			"steps": steps,
			"forks": _forks(entry, main, len(steps)),
		}
	return list(flows.values())


def _view(entry: dict, taken: set[str]) -> dict | None:
	"""What an option and a demo state have in common. None without a picture key of its own."""
	pic = entry.get("pic")
	if not isinstance(pic, str) or not VIEW.fullmatch(pic) or pic in taken:
		return None

	taken.add(pic)
	view = {"pic": pic, "path": _text(entry.get("path"), 500)}
	if entry.get("live") is True:
		view["live"] = True
	if why := _text(entry.get("why"), 300):
		view["why"] = why
	if entry.get("reason") in REASONS:
		view["reason"] = entry["reason"]
	return view


def _sets(raw: dict, known: set[str]) -> list[dict]:
	"""Every `<Variants>` set with its options, those without a picture too."""
	sets, taken = {}, set()
	for entry in _dicts(raw.get("sets"), MAX_SETS):
		key = entry.get("id")
		if not isinstance(key, str) or not SET_ID.fullmatch(key) or key in sets:
			continue

		options = []
		for option in _dicts(entry.get("options"), MAX_OPTIONS):
			view = _view(option, taken)
			if view and view["pic"].startswith(f"{key}:"):
				texts = {name: _text(option.get(name), 160) for name in ("value", "label", "author", "from")}
				part = _box(option.get("part"))
				options.append(
					{
						**texts,
						"isDefault": option.get("isDefault") is True,
						**({"part": part} if part else {}),
						**view,
					}
				)
		screen = _id(entry.get("screen"))
		sets[key] = {
			"id": key,
			"key": _text(entry.get("key"), 160),
			"name": _text(entry.get("name"), 160),
			"file": _text(entry.get("file"), 300),
			"page": _text(entry.get("page"), 300),
			"screen": screen if screen in known else "",
			"under": _text(entry.get("under"), 300),
			"part": _box(entry.get("part")),
			"options": options,
		}
	return [one for one in sets.values() if one["options"]]


def _states(raw: dict, known: set[str], sets: list[dict]) -> list[dict]:
	"""Every other look of a screen, or of one option of a set."""
	owners = {(one["id"], option["value"]) for one in sets for option in one["options"]}
	states, taken = [], set()
	for entry in _dicts(raw.get("states"), MAX_STATES):
		view = _view(entry, taken)
		if not view or not view["pic"].startswith("st:"):
			continue

		screen = _id(entry.get("screen"))
		state = {
			"screen": screen if screen in known else "",
			"kind": "role" if entry.get("kind") == "role" else "state",
			**{name: _text(entry.get(name), 160) for name in ("name", "key", "option")},
			"app": entry.get("app") is True,
			**view,
		}
		if entry.get("set") is not None:
			owner = (_text(entry.get("set"), 90), _text(entry.get("of"), 160))
			if owner not in owners:
				continue
			state |= {"set": owner[0], "of": owner[1]}
		states.append(state)
	return states


def _pairs(given, keys: list[str], files: dict, *sizes: str) -> dict:
	"""Per key, the numbers of the light and the dark picture, when every size of both was sent."""
	pairs = {}
	for key in keys if isinstance(given, dict) else ():
		pair = given.get(key)
		if not isinstance(pair, list) or len(pair) != 2:
			continue
		numbers = [_whole(number, 9999) for number in pair]
		if all(n is not None and f"{n}-{size}" in files for n in numbers for size in sizes):
			pairs[key] = numbers
	return pairs


def _box(raw) -> list[int] | None:
	box = [_whole(side, 4000) for side in raw] if isinstance(raw, list) and len(raw) == 4 else [None]
	return box if None not in box and box[2] and box[3] else None


def _tall(raw: dict, pics: dict, files: dict) -> dict:
	"""What scrolls on a picture, per key of `pics`: the parts that do, each with a tall picture, and what lies over them."""
	given = raw.get("tall") if isinstance(raw.get("tall"), dict) else {}
	tall = {}
	for key in pics:
		entry = given.get(key) if isinstance(given.get(key), dict) else {}
		parts = []
		for part in _dicts(entry.get("parts"), 3):
			at, top, full = (
				_box(part.get("at")),
				_whole(part.get("top"), 100_000),
				_whole(part.get("full"), 4000),
			)
			pair = part.get("pics") if isinstance(part.get("pics"), list) else []
			numbers = [_whole(number, 9999) for number in pair]
			if (
				at
				and top is not None
				and full
				and len(numbers) == 2
				and all(f"{n}-t" in files for n in numbers)
			):
				parts.append({"at": at, "top": top, "full": full, "pics": numbers})
		if parts:
			over = entry.get("over") if isinstance(entry.get("over"), list) else []
			tall[key] = {"over": [box for box in map(_box, over[:12]) if box], "parts": parts}
	return tall


def clean(raw: dict, files: dict) -> dict:
	"""The map, built again from the parts of a recording this module knows. Nothing else in it is kept."""
	screens = _screens(raw)
	known = {screen["id"] for screen in screens}
	flows = _flows(raw, known)
	areas = [
		{
			"name": _text(entry.get("name"), 120),
			"ids": [i for i in entry.get("ids", []) if isinstance(i, str) and i in known]
			if isinstance(entry.get("ids"), list)
			else [],
		}
		for entry in _dicts(raw.get("areas"), MAX_SCREENS)
	]
	links = [
		list(pair)
		for pair in (raw.get("links") if isinstance(raw.get("links"), list) else [])[:4000]
		if isinstance(pair, list) and len(pair) == 2 and all(isinstance(i, str) and i in known for i in pair)
	]
	sets = _sets(raw, known)
	states = _states(raw, known, sets)
	views = [option for one in sets for option in one["options"]] + states
	# A screen by its id, a step as `flow:<id>:<n>`, an option and a state by the key they name.
	steps = [f"flow:{flow['id']}:{i}" for flow in flows for i in range(len(flow["steps"]))]
	pics = _pairs(
		raw.get("pics"), [s["id"] for s in screens] + steps + [view["pic"] for view in views], files, "s", "l"
	)
	pending = raw.get("pending") is True
	unfinished = raw.get("unfinished") is True
	for view in views:
		if view["pic"] in pics:
			view.pop("why", None)
			view.pop("reason", None)
		elif not pending:
			view.setdefault("why", frappe._("There was no time left to draw it."))
	size = raw.get("size") if isinstance(raw.get("size"), dict) else {}
	home = _id(raw.get("home"))
	return {
		"v": RECORDER,
		"size": {"w": _whole(size.get("w"), 4000) or 1280, "h": _whole(size.get("h"), 4000) or 800},
		"title": _text(raw.get("title"), 200),
		"theme": raw.get("theme") if raw.get("theme") in ("light", "dark") else "",
		"home": home if home in known else "",
		"screens": screens,
		"areas": [area for area in areas if area["ids"]],
		"links": links,
		"flows": flows,
		"sets": sets,
		"states": states,
		"problems": [_text(p, 500) for p in raw["problems"][:60] if isinstance(p, str)]
		if isinstance(raw.get("problems"), list)
		else [],
		"pics": pics,
		"parts": _pairs(raw.get("parts"), [view["pic"] for view in views if view["pic"] in pics], files, "p"),
		"tall": _tall(raw, pics, files),
		**({"pending": True} if pending else {}),
		**({"unfinished": True} if unfinished else {}),
	}


def pictures(raw) -> dict[str, bytes]:
	"""The recording's pictures, decoded, and what is on each. One that is not a WebP, or too large, is left out."""
	kept = {}
	total = 0
	for key, data in raw.items() if isinstance(raw, dict) else ():
		if isinstance(key, str) and ELEMENTS.fullmatch(key):
			listed = _elements(data)
			total += len(listed)
			if listed and total <= MAX_PICTURES:
				kept[key] = listed
			continue
		if not isinstance(key, str) or not PICTURE.fullmatch(key) or not isinstance(data, str):
			continue
		try:
			picture = base64.b64decode(data, validate=True)
		except ValueError:
			continue
		total += len(picture)
		if (
			picture[:4] != b"RIFF"
			or picture[8:12] != b"WEBP"
			or len(picture) > MAX_PICTURE
			or total > MAX_PICTURES
		):
			continue
		kept[key] = picture
	return kept


def _elements(data) -> bytes:
	"""What is on a picture (checkd/record-lib.mjs `__elements`): each element's place in the page, its box, its tag, its
	words and its label. A pin on the picture is on one of them."""
	try:
		rows = json.loads(base64.b64decode(data, validate=True)) if isinstance(data, str) else None
	except ValueError:
		return b""

	kept = []
	for row in rows[:MAX_ELEMENTS] if isinstance(rows, list) else ():
		if not isinstance(row, list) or len(row) != 8 or not isinstance(row[0], str):
			continue
		box = [_whole(side, 4000) for side in row[1:5]]
		if PLACE.fullmatch(row[0]) and None not in box:
			kept.append([row[0], *box, _text(row[5], 40), _text(row[6], 80), _text(row[7], 80)])
	return json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode() if kept else b""


def file_name(key: str) -> str:
	"""`12-s.webp`, or `12-e.json` for what is on that picture."""
	return f"{key}.json" if ELEMENTS.fullmatch(key) else f"{key}.webp"


def store(name: str, answer: dict, rev: str, had: dict[str, str] | None = None) -> str:
	"""Keep a recording as the current map of a Prototype. Returns its stamp, or "" when it shows nothing.

	`rev` is the tree the recording was made of, read before it started, so a
	file written meanwhile leaves the map stale (as in `thumbnails.store`).
	`had` is the pictures of an earlier recording this one still shows, by path.
	"""
	from sketch import map_views

	files = {**pictures(answer.get("files")), **(had or {})}
	recording = clean(answer.get("map") if isinstance(answer.get("map"), dict) else {}, files)
	if not recording["screens"]:
		return ""

	if recording.get("pending"):
		files |= map_views.carried(name, recording, files)
		recording = clean(recording, files)
	plan = json.dumps(answer.get("plan")) if recording.get("pending") else ""
	if len(plan) > MAX_PLAN:
		recording, plan = clean({**recording, "pending": False, "unfinished": True}, files), ""

	stamp = str(time.time_ns())
	folder = os.path.join(map_dir(name), stamp)
	os.makedirs(folder)
	try:
		for key in _used(recording) & files.keys():
			_keep(files[key], os.path.join(folder, file_name(key)))
		with open(os.path.join(folder, MAP), "w", encoding="utf-8") as handle:
			json.dump(recording, handle, ensure_ascii=False, separators=(",", ":"))
		if plan:
			with open(os.path.join(folder, PLAN), "w", encoding="utf-8") as handle:
				handle.write(plan)
	except Exception:
		shutil.rmtree(folder, ignore_errors=True)
		raise

	stored = meta(name)
	before = stored.get("stamp")
	unfinished = int(time.time()) if answer["map"].get("unfinished") is True else 0
	_save_meta(
		name,
		stamp=stamp,
		before=before,
		rev=rev,
		recorder=RECORDER,
		pending=bool(plan),
		unfinished=unfinished,
		failed="",
		error="",
	)
	# A page may still show the map before the one that was pending.
	kept = (stamp, before, stored.get("before") if stored.get("pending") else None)
	for entry in os.listdir(map_dir(name)):
		if STAMP.fullmatch(entry) and entry not in kept:
			shutil.rmtree(os.path.join(map_dir(name), entry), ignore_errors=True)
	return stamp


def _used(recording: dict) -> set[str]:
	used = {
		f"{number}-{size}"
		for pair in recording["pics"].values()
		for number in pair
		for size in ("s", "l", "e")
	}
	used |= {f"{number}-p" for pair in recording["parts"].values() for number in pair}
	return used | {
		f"{number}-t"
		for tall in recording["tall"].values()
		for part in tall["parts"]
		for number in part["pics"]
	}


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


def _owner_key(owner: str) -> str:
	return f"sketch-map-owner|{owner}"


def recording(name: str) -> bool:
	"""True while a recording is queued or running. False when Redis cannot say."""
	from frappe.utils.background_jobs import is_job_enqueued

	try:
		return is_job_enqueued(job_id(name)) or bool(frappe.cache().get_value(_busy_key(name)))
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
		and stored.get("recorder") == RECORDER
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
		and stored.get("failed_by") == RECORDER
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

	try:
		stamp = store(name, answer, rev) if answer.get("status") == "ok" else ""
	except Exception:
		frappe.logger("sketch").error(f"map not stored for {name}", exc_info=True)
		answer, stamp = {"errors": [{"message": frappe._("The map was made and could not be saved.")}]}, ""
	if not stamp:
		# Remembered with the tree it failed on, so a tree that does not open is not tried again by every reader.
		_save_meta(name, failed=rev, failed_by=RECORDER, failed_at=int(time.time()), error=failure(answer))
	elif meta(name).get("pending"):
		map_views.queue(name)
	return stamp


def failure(answer: dict) -> str:
	"""Why there is no map, for the person reading, who may be a guest. The Prototype's own error when it has one."""
	first = next((e for e in _dicts(answer.get("errors"), 5) if e.get("message")), None)
	if first and first.get("kind") == "checkd":
		# Playwright's words: "page.goto: … at http://127.0.0.1:8000/…?sig=…", then its call log or a stack.
		said = re.sub(r"^\w+\.\w+: ", "", str(first["message"]).split("\n")[0])
		first = None if "://" in said else {"message": said}
	if not first:
		return frappe._("No screen of this prototype could be opened.")

	place = _text(first.get("file"), 200)
	return f"{place}: {_text(first['message'], 300)}" if place else _text(first["message"], 300)


def request_refresh(name: str, *, after_commit: bool = True, visitor: bool = False) -> bool:
	"""Ask for a recording in the background, at most one per Prototype at a time. Never raises.

	True when one is on its way, False when the account has used up its share
	or nothing could be queued. An account has one at a time: while another
	Prototype of its owner is recorded this answers True and queues nothing,
	and the page that waits asks again.

	`after_commit=False` is for a page load, which Frappe never commits.
	`visitor` is somebody who may only look: the account it counts for is `VISITORS`.
	"""
	from sketch import map_views, throttle

	try:
		if recording(name):
			return True
		rest = map_views.due(name)
		if rest and (not visitor or map_views.recording(name)):
			return map_views.queue(name)

		account = VISITORS if visitor else frappe.db.get_value("Sketch Prototype", name, "owner")
		other = frappe.cache().get_value(_owner_key(account))
		if other and other != name and (recording(other) or map_views.recording(other)):
			return True

		if not throttle.allow(f"maps|{account}", RECORDINGS_PER_ACCOUNT, RECORDING_WINDOW):
			return False

		if rest:
			frappe.cache().set_value(_owner_key(account), name, expires_in_sec=ONE_AT_A_TIME)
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
		frappe.cache().set_value(_owner_key(account), name, expires_in_sec=ONE_AT_A_TIME)
		return True
	except Exception:
		frappe.logger("sketch").error(f"map recording not queued for {name}", exc_info=True)
		return False


def opened(name: str, *, may_refresh: bool) -> dict:
	"""Somebody opened the map. Asks for a recording when one is due, and returns `state`.

	The owner and invited editors get a new recording whenever the tree has
	changed. Anyone else only gets the first one, with its second part when that
	got lost, and all of them together one at a time: a stranger must not be
	able to buy browser runs by reading (the rule `api` has for thumbnails).
	"""
	from sketch import map_views

	if time.time() - last_opened(name) > 24 * 3600:
		_note_opened(name)

	now = state(name)
	if now["state"] == "missing" or (now["state"] == "stale" and (may_refresh or map_views.due(name))):
		now["recording"] = request_refresh(name, after_commit=False, visitor=not may_refresh)
	return now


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
