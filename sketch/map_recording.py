# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""What a recording of a Prototype's map may hold, and the gate it comes through.

It is data from a page that ran a stranger's code. `clean` builds the map again
from the parts it recognises, `pictures` keeps what is a WebP, what is on each
and the bundles of stills, and nothing else in the answer reaches the disk
(`sketch/maps.py`). A bundle is a Prototype's own markup, and nothing here reads
it: it is served as text (`sketch/map_file.py`), and the reader's browser draws
it only where nothing in it can act (`runtime/map/copies.ts`).
"""

import base64
import gzip
import json
import re

import frappe

#: Counted up when the recorder learns to do better, so maps made before are made again when they are next opened.
RECORDER = 10

MAX_PICTURE = 1_500_000
#: One bundle of stills, as it is compressed. checkd holds it to 16 MB when it is not (checkd/copies.mjs).
MAX_COPIES = 3_000_000
MAX_PICTURES = 60_000_000
MAX_SCREENS = 300
MAX_FLOWS = 60
MAX_STEPS = 60
MAX_SETS = 200
MAX_OPTIONS = 100
MAX_STATES = 1000
MAX_ELEMENTS = 500

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,159}")
PICTURE = re.compile(r"\d{1,4}-[slp]")
ELEMENTS = re.compile(r"\d{1,4}-e")
COPIES = re.compile(r"\d{1,4}-c")
PLACE = re.compile(r"\d{1,4}(?:\.\d{1,4}){0,59}")
SET_ID = re.compile(r"var:[a-z0-9-]{1,80}")
VIEW = re.compile(r"(?:var|st):[a-z0-9:-]{1,390}")
#: Why there is no picture, for the Canvas to act on (`Reason` in runtime/record/types.ts). `why` is for people.
REASONS = ("no-page", "same")


def text(value, most: int) -> str:
	"""`value` cut to `most`. Half an emoji, which a page can cut a word down to, has no UTF-8 and is dropped."""
	return value[:most].encode("utf-8", "ignore").decode() if isinstance(value, str) else ""


def _whole(value, most: int) -> int | None:
	"""`value` as a whole number from 0 up to `most`, else None. A bool is not one."""
	if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value <= most:
		return None

	return int(value)


def dicts(value, most: int) -> list[dict]:
	return [entry for entry in value[:most] if isinstance(entry, dict)] if isinstance(value, list) else []


def _id(value) -> str:
	return value if isinstance(value, str) and ID.fullmatch(value) else ""


def _screens(raw: dict) -> list[dict]:
	screens = {}
	for entry in dicts(raw.get("screens"), MAX_SCREENS):
		key = _id(entry.get("id"))
		if key and key not in screens:
			screens[key] = {
				"id": key,
				"name": text(entry.get("name"), 120) or key,
				"route": text(entry.get("route"), 300),
				"path": text(entry.get("path"), 500),
				"area": text(entry.get("area"), 120),
				"parent": _id(entry.get("parent")),
				"linked": entry.get("linked") is True,
				"problem": text(entry.get("problem"), 300),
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
	for entry in dicts(raw.get("steps"), MAX_STEPS):
		screen = _id(entry.get("screen"))
		step = {
			"name": text(entry.get("name"), 200),
			"label": text(entry.get("label"), 120),
			"note": text(entry.get("note"), 500),
			"screen": screen if screen in known else "",
			"path": text(entry.get("path"), 500),
			"overlay": entry.get("overlay") is True,
			"problem": text(entry.get("problem"), 500),
		}
		at = _spot(entry.get("at"))
		steps.append({**step, "at": at} if at else step)
	return steps


def _forks(raw: dict, main: int, count: int) -> list[dict]:
	"""The places a flow splits, each path inside the list of steps. One that points outside it is left out."""
	forks = []
	for entry in dicts(raw.get("forks"), 12):
		after = _whole(entry.get("after"), main - 1)
		if after is None or any(fork["after"] == after for fork in forks):
			continue

		paths = []
		for way in dicts(entry.get("paths"), 6):
			start, length = _whole(way.get("from"), count), _whole(way.get("count"), count)
			if start is None or length is None or (length and not main <= start <= count - length):
				continue
			path = {"label": text(way.get("label"), 120), "from": start, "count": length}
			back = _whole(way.get("back"), main - 1)
			paths.append(path if back is None else {**path, "back": back})
		if paths:
			forks.append(
				{
					"after": after,
					"question": text(entry.get("question"), 200),
					"first": text(entry.get("first"), 120),
					"paths": paths,
				}
			)
	return forks


def _flows(raw: dict, known: set[str]) -> list[dict]:
	flows = {}
	for entry in dicts(raw.get("flows"), MAX_FLOWS):
		key = _id(entry.get("id"))
		steps = _steps(entry, known)
		main = _whole(entry.get("main"), len(steps))
		if not key or key in flows or not steps or not main:
			continue
		flows[key] = {
			"id": key,
			"name": text(entry.get("name"), 160) or key,
			"goal": text(entry.get("goal"), 300),
			"role": text(entry.get("role"), 80),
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
	view = {"pic": pic, "path": text(entry.get("path"), 500)}
	if entry.get("live") is True:
		view["live"] = True
	if why := text(entry.get("why"), 300):
		view["why"] = why
	if entry.get("reason") in REASONS:
		view["reason"] = entry["reason"]
	return view


def _sets(raw: dict, known: set[str]) -> list[dict]:
	"""Every `<Variants>` set with its options, those without a picture too."""
	sets, taken = {}, set()
	for entry in dicts(raw.get("sets"), MAX_SETS):
		key = entry.get("id")
		if not isinstance(key, str) or not SET_ID.fullmatch(key) or key in sets:
			continue

		options = []
		for option in dicts(entry.get("options"), MAX_OPTIONS):
			view = _view(option, taken)
			if view and view["pic"].startswith(f"{key}:"):
				texts = {name: text(option.get(name), 160) for name in ("value", "label", "author", "from")}
				part = _box(option.get("part"))
				card = part and _corners(option.get("card"))
				options.append(
					{
						**texts,
						"isDefault": option.get("isDefault") is True,
						**({"part": part} if part else {}),
						**({"card": card} if card else {}),
						**view,
					}
				)
		screen = _id(entry.get("screen"))
		sets[key] = {
			"id": key,
			"key": text(entry.get("key"), 160),
			"name": text(entry.get("name"), 160),
			"file": text(entry.get("file"), 300),
			"page": text(entry.get("page"), 300),
			"screen": screen if screen in known else "",
			"under": text(entry.get("under"), 300),
			"part": _box(entry.get("part")),
			"options": options,
		}
	return [one for one in sets.values() if one["options"]]


def _states(raw: dict, known: set[str], sets: list[dict]) -> list[dict]:
	"""Every other look of a screen, or of one option of a set."""
	owners = {(one["id"], option["value"]) for one in sets for option in one["options"]}
	states, taken = [], set()
	for entry in dicts(raw.get("states"), MAX_STATES):
		view = _view(entry, taken)
		if not view or not view["pic"].startswith("st:"):
			continue

		screen = _id(entry.get("screen"))
		state = {
			"screen": screen if screen in known else "",
			"kind": "role" if entry.get("kind") == "role" else "state",
			**{name: text(entry.get(name), 160) for name in ("name", "key", "option")},
			"app": entry.get("app") is True,
			**view,
		}
		if entry.get("set") is not None:
			owner = (text(entry.get("set"), 90), text(entry.get("of"), 160))
			if owner not in owners:
				continue
			state |= {"set": owner[0], "of": owner[1]}
		states.append(state)
	return states


def _pairs(given, keys: list[str], files: dict, size: str) -> dict:
	"""Per key, the numbers of the light and the dark picture, when both were sent."""
	pairs = {}
	for key in keys if isinstance(given, dict) else ():
		pair = given.get(key)
		if not isinstance(pair, list) or len(pair) != 2:
			continue
		numbers = [_whole(number, 9999) for number in pair]
		if all(n is not None and f"{n}-{size}" in files for n in numbers):
			pairs[key] = numbers
	return pairs


def _corners(raw) -> list[int] | None:
	four = [_whole(side, 4000) for side in raw] if isinstance(raw, list) and len(raw) == 4 else [None]
	return four if None not in four else None


def _box(raw) -> list[int] | None:
	box = _corners(raw)
	return box if box and box[2] and box[3] else None


def _copies(raw, pics: dict, files: dict) -> dict:
	"""Per key of `pics`, where its still is: the number of the bundle, and its place in there."""
	copies = {}
	for key in pics if isinstance(raw, dict) else ():
		at = raw.get(key)
		numbers = [_whole(number, 9999) for number in at] if isinstance(at, list) and len(at) == 2 else [None]
		if None not in numbers and f"{numbers[0]}-c" in files:
			copies[key] = numbers
	return copies


def clean(raw: dict, files: dict) -> dict:
	"""The map, built again from the parts of a recording this module knows. Nothing else in it is kept."""
	screens = _screens(raw)
	known = {screen["id"] for screen in screens}
	flows = _flows(raw, known)
	areas = [
		{
			"name": text(entry.get("name"), 120),
			"ids": [i for i in entry.get("ids", []) if isinstance(i, str) and i in known]
			if isinstance(entry.get("ids"), list)
			else [],
		}
		for entry in dicts(raw.get("areas"), MAX_SCREENS)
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
		raw.get("pics"), [s["id"] for s in screens] + steps + [view["pic"] for view in views], files, "s"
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
		"title": text(raw.get("title"), 200),
		"theme": raw.get("theme") if raw.get("theme") in ("light", "dark") else "",
		"home": home if home in known else "",
		"screens": screens,
		"areas": [area for area in areas if area["ids"]],
		"links": links,
		"flows": flows,
		"sets": sets,
		"states": states,
		"problems": [text(p, 500) for p in raw["problems"][:60] if isinstance(p, str)]
		if isinstance(raw.get("problems"), list)
		else [],
		"pics": pics,
		"parts": _pairs(raw.get("parts"), [view["pic"] for view in views if view["pic"] in pics], files, "p"),
		"copies": _copies(raw.get("copies"), pics, files),
		"photos": _pairs(raw.get("photos"), list(pics), files, "l"),
		**({"pending": True} if pending else {}),
		**({"unfinished": True} if unfinished else {}),
	}


def pictures(raw) -> dict[str, bytes]:
	"""The recording's files, decoded. A picture that is not a WebP, and what is too large, is left out."""
	kept = {}
	total = 0
	for key, data in raw.items() if isinstance(raw, dict) else ():
		if isinstance(key, str) and ELEMENTS.fullmatch(key):
			listed = _elements(data)
			total += len(listed)
			if listed and total <= MAX_PICTURES:
				kept[key] = listed
			continue
		if not isinstance(key, str) or not isinstance(data, str):
			continue
		bundle = bool(COPIES.fullmatch(key))
		if not bundle and not PICTURE.fullmatch(key):
			continue
		try:
			picture = base64.b64decode(data, validate=True)
		except ValueError:
			continue
		total += len(picture)
		if not bundle and (picture[:4] != b"RIFF" or picture[8:12] != b"WEBP"):
			continue
		if len(picture) > (MAX_COPIES if bundle else MAX_PICTURE) or total > MAX_PICTURES:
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
			kept.append([row[0], *box, text(row[5], 40), text(row[6], 80), text(row[7], 80)])
	return json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode() if kept else b""


def pack_lists(files: dict) -> bytes:
	"""What is on every picture, in one file by the picture's number: the lists of two pages are nearly the same."""
	lists = ",".join(f'"{key[:-2]}":{listed.decode()}' for key, listed in files.items())
	return gzip.compress(f"{{{lists}}}".encode(), mtime=0)


def unpack_lists(packed: bytes) -> dict[str, bytes]:
	return {
		f"{number}-e": json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
		for number, rows in json.loads(gzip.decompress(packed)).items()
	}


def file_name(key: str) -> str:
	"""`12-s.webp`, or `12-c.br` for a bundle of stills."""
	return f"{key}.br" if COPIES.fullmatch(key) else f"{key}.webp"


def used(recording: dict) -> set[str]:
	"""The keys of the pictures a recording shows."""
	keys = {
		f"{number}-{size}" for pair in recording["pics"].values() for number in pair for size in ("s", "e")
	}
	keys |= {f"{number}-p" for pair in recording["parts"].values() for number in pair}
	keys |= {f"{number}-l" for pair in recording["photos"].values() for number in pair}
	return keys | {f"{bundle}-c" for bundle, _ in recording["copies"].values()}
