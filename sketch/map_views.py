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

import frappe

from sketch import checkd, maps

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
		return bool(frappe.cache().get_value(_key(name)))
	except Exception:
		return False


def due(name: str) -> bool:
	"""True when the current map is of the tree as it is now and lacks only its second part."""
	stored = maps.meta(name)
	return (
		bool(stored.get("pending"))
		and stored.get("rev") == maps.revision(name)
		and stored.get("recorder") == maps.RECORDER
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
		if then == "stopped" and due(name):
			queue(name, aside + 1)
		elif then == "busy":
			# Not this Prototype's fault. The map stays pending, and a page that waits asks again in a moment.
			frappe.cache().set_value(_key(name), 1, expires_in_sec=20)
		else:
			frappe.cache().delete_value(_key(name))


def _read(name: str, stamp: str, filename: str) -> dict:
	with open(os.path.join(maps.map_dir(name), stamp, filename), encoding="utf-8") as handle:
		return json.load(handle)


def store(name: str, stamp: str, answer: dict) -> str:
	"""The map as it is with what the second part brought. One that failed leaves what there was, and is made again later."""
	first = _read(name, stamp, maps.MAP)
	folder = os.path.join(maps.map_dir(name), stamp)
	had = {entry[:-5]: os.path.join(folder, entry) for entry in os.listdir(folder) if entry.endswith(".webp")}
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
	for part in ("pics", "tall"):
		# What the first part drew is not the second one's to change.
		whole[part] = {**(more[part] if isinstance(more.get(part), dict) else {}), **first[part]}
	whole["unfinished"] = more.get("unfinished") is True or bool(maps.meta(name).get("unfinished"))
	return maps.store(name, {"map": whole, "files": answer.get("files")}, maps.meta(name)["rev"], had)
