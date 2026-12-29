# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The second part of a map: a picture of every option of every `<Variants>` set and of every demo state.

`maps.record` stores the screens and flows and says `pending`; the job here
draws the rest from the plan that recording left and stores the whole map in
its place. Nobody waits for it, so it steps aside for every other job on the
queue, and one that fails costs the first part nothing: what has no picture
says why.
"""

import json
import os
from urllib.parse import parse_qsl, urlencode

import frappe

from sketch import checkd, map_recording, maps

#: How often the job gives its worker to somebody else before it stays.
STEPS_ASIDE = 3

#: How long a queued or running job counts as on its way, in seconds.
ON_ITS_WAY = 1800

JOB = "sketch-views-"


def _key(name: str) -> str:
	return f"sketch-map-views|{name}"


def recording(name: str) -> bool:
	"""True while the options and states are on their way. False when Redis cannot say."""
	try:
		return bool(frappe.cache().exists(_key(name)))
	except Exception:
		return False


def due(name: str) -> bool:
	"""True when the current map is of the tree as it is now and lacks only its second part."""
	stored = maps.meta(name)
	return (
		bool(stored.get("pending"))
		and stored.get("rev") == maps.revision(name)
		and stored.get("recorder") == map_recording.RECORDER
	)


def queue(name: str, aside: int = 0) -> bool:
	"""Ask for the second part, behind all that waits. `aside` is how often it gave its place away."""
	if recording(name) and not aside:
		return True

	frappe.cache().set_value(_key(name), 1, expires_in_sec=ON_ITS_WAY)
	frappe.enqueue(
		"sketch.map_views.record",
		queue="long",
		timeout=maps.ONE_AT_A_TIME,
		name=name,
		aside=aside,
		job_id=f"{JOB}{name}-{frappe.generate_hash(length=8)}",
	)
	return True


def _others_wait() -> bool:
	from frappe.utils.background_jobs import get_queue

	return any(JOB not in job for job in get_queue("long").job_ids)


def record(name: str, aside: int = 0) -> str:
	"""Draw the options and states of the current map. The body of the background job. Returns the new stamp, or ""."""
	then = ""
	try:
		if not due(name) or not frappe.db.exists("Sketch Prototype", name):
			return ""

		stamp = maps.meta(name)["stamp"]
		plan = _read(name, stamp, maps.PLAN)

		def wanted() -> bool:
			return due(name) and (aside >= STEPS_ASIDE or not _others_wait())

		answer = checkd.record_views(frappe.get_doc("Sketch Prototype", name), plan, wanted)
		if answer.get("status") in ("stopped", "busy"):
			then = answer["status"]
			return ""
		if not due(name) or maps.meta(name).get("stamp") != stamp:
			return ""
		return store(name, stamp, answer)
	except Exception:
		frappe.logger("sketch").error(f"options and states not drawn for {name}", exc_info=True)
		return ""
	finally:
		if then == "stopped" and aside < STEPS_ASIDE and due(name):
			queue(name, aside + 1)
		elif then == "busy":
			# Not this Prototype's fault. The map stays pending, and a page that waits asks again in a moment.
			frappe.cache().set_value(_key(name), 1, expires_in_sec=20)
		else:
			frappe.cache().delete_value(_key(name))


def _read(name: str, stamp: str, filename: str) -> dict:
	with open(os.path.join(maps.map_dir(name), stamp, filename), encoding="utf-8") as handle:
		return json.load(handle)


def carried(name: str, new: dict, files: dict) -> dict[str, str | bytes]:
	"""Until the second part is there, options and states look as they did before, so the tiles stay as they were.

	Adds them to the first part (`new`), under numbers its own `files` do not
	have, and returns their files as `maps.store` takes them. An
	option that is back (Undo) can still be on the map before the last.
	"""
	stored = maps.meta(name)
	had: dict[str, str | bytes] = {}
	for stamp in (stored.get("before"), stored.get("stamp")):
		try:
			old = _read(name, stamp, maps.MAP) if stamp else {}
		except (OSError, ValueError):
			continue
		if stamp == stored.get("stamp"):
			_add_states(new, old)
		start = 1 + max((int(key.split("-")[0]) for key in [*files, *had]), default=-1)
		had |= _add_looks(name, stamp, new, old, start) if old else {}
	return had


def _add_states(new: dict, old: dict) -> None:
	"""In the order they had. Which screens a role changes is only known once the second part has looked."""
	listed = {one["pic"] for one in new["states"]}
	moved = _moved(new, old)
	states = {}
	for one in old.get("states", []):
		at = _address(one, one["screen"], one.get("set"), new, moved)
		if at or one["pic"] in listed:
			states[one["pic"]] = {key: one[key] for key in one if key not in ("path", "live")} | at
	for one in new["states"]:
		was = states.get(one["pic"], one)
		states[one["pic"]] = {**was, **one, "path": was.get("path", one["path"])}
	new["states"] = list(states.values())


def _default(one: dict) -> str:
	return next((o for o in one["options"] if o["isDefault"]), one["options"][0])["value"]


def _moved(new: dict, old: dict) -> list[dict]:
	"""The sets, as they were, that open on another option now."""
	now = {one["id"]: _default(one) for one in new["sets"]}
	return [one for one in old.get("sets", []) if now.get(one["id"]) != _default(one)]


def _address(was: dict, screen: str, own: str | None, new: dict, moved: list[dict]) -> dict:
	"""The `path` and `live` an option or a state had, as far as they still open what its picture shows.

	Nothing when its page is gone. A page that opens on another option of a set
	now is asked for the one it had. One of these sets can be on a page without
	the map knowing, so then none is `live`.
	"""
	if screen not in {one["id"] for one in new["screens"]}:
		return {}
	path = was["path"]
	for one in moved:
		# Not one in a dialog or behind a click: its name in the address would open that.
		if one["id"] == own or (one["screen"] == screen and one["page"] and not one["under"]):
			path = _with_option(path, one["key"], _default(one))
	return {"path": path, **({"live": True} if was.get("live") and not moved else {})}


def _with_option(path: str, key: str, value: str) -> str:
	"""The address with this option of a set in it, unless it names one. Written as in runtime/record/address.ts."""
	at, _, query = path.partition("?")
	every = dict(parse_qsl(query, keep_blank_values=True))
	picks = [pick for pick in every.get("v", "").split(",") if pick]
	if any(pick.startswith(f"{key}.") for pick in picks):
		return path
	return f"{at}?{urlencode({**every, 'v': ','.join([*picks, f'{key}.{value}'])}, safe='/,@')}"


def _add_looks(name: str, stamp: str, new: dict, old: dict, start: int) -> dict[str, str | bytes]:
	sets = {one["id"]: one for one in old.get("sets", [])}
	moved = _moved(new, old)
	new["sets"] = [
		_as_before(one, sets[one["id"]], new, moved) if one["id"] in sets else one for one in new["sets"]
	]
	listed = {one["pic"] for one in new["states"]} | {o["pic"] for one in new["sets"] for o in one["options"]}
	views = _looks(old, lambda key: key in listed)
	numbers: dict[int, int] = {}

	def number(was: int) -> int:
		return numbers.setdefault(was, start + len(numbers))

	for part in ("pics", "parts", "photos"):
		new[part] |= {key: [*map(number, pair)] for key, pair in views[part].items()}
	new["copies"] |= {key: [number(bundle), i] for key, (bundle, i) in views["copies"].items()}
	files = {tuple(key.split("-")): file for key, file in stored_files(name, stamp).items()}
	return {f"{numbers[int(was)]}-{size}": file for (was, size), file in files.items() if int(was) in numbers}


#: What only the second part knows of an option, beside `live`.
DRAWN = ("part", "card", "why", "reason")


def _as_before(one: dict, old: dict, new: dict, moved: list[dict]) -> dict:
	"""A set as it is now, where and with the part of the page it had."""
	was = {option["value"]: option for option in old["options"]}
	there = old["screen"] in {screen["id"] for screen in new["screens"]}

	def as_before(option: dict) -> dict:
		if option["value"] not in was:
			return option
		before = was[option["value"]]
		return {
			**{key: value for key, value in option.items() if key not in (*DRAWN, "live")},
			**{key: before[key] for key in DRAWN if key in before},
			**_address(before, old["screen"], old["id"], new, moved),
		}

	return {
		**one,
		**{key: old[key] for key in ("part", *(("page", "screen", "under") if there else ()))},
		"options": [as_before(option) for option in one["options"]],
	}


def _looks(recording: dict, wanted) -> dict:
	return {
		part: {key: value for key, value in recording.get(part, {}).items() if wanted(key)}
		for part in ("pics", "parts", "copies", "photos")
	}


def stored_files(name: str, stamp: str) -> dict[str, str | bytes]:
	"""The files of a recording by key: the path of each, and what is on a picture itself, as those are one file."""
	folder = os.path.join(maps.map_dir(name), stamp)
	files = {
		entry.split(".")[0]: os.path.join(folder, entry)
		for entry in os.listdir(folder)
		if entry.endswith((".webp", ".br"))
	}
	try:
		with open(os.path.join(folder, maps.LISTS), "rb") as handle:
			return files | map_recording.unpack_lists(handle.read())
	except (OSError, ValueError):
		return files


def store(name: str, stamp: str, answer: dict) -> str:
	"""The map as it is with what the second part brought. One that failed leaves what there was, and is made again later."""
	first = _read(name, stamp, maps.MAP)
	if answer.get("status") == "ok":
		# Without the looks it had from the map before (`carried`), whose numbers are used again.
		first |= _looks(first, lambda key: not map_recording.VIEW.fullmatch(key))
	used = map_recording.used(first)
	had = {key: file for key, file in stored_files(name, stamp).items() if key in used}
	more = (
		answer.get("map")
		if answer.get("status") == "ok" and isinstance(answer.get("map"), dict)
		else {"unfinished": True}
	)
	whole = {
		**first,
		**{part: more[part] for part in ("sets", "states", "parts") if part in more},
		"pending": False,
	}
	for part in ("pics", "copies", "photos"):
		# What the first part drew is not the second one's to change.
		whole[part] = {**(more[part] if isinstance(more.get(part), dict) else {}), **first[part]}
	whole["unfinished"] = more.get("unfinished") is True or bool(maps.meta(name).get("unfinished"))
	return maps.store(name, {"map": whole, "files": answer.get("files")}, maps.meta(name)["rev"], had)
