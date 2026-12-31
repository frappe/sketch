# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who a recorded map may still name.

A recording names the editors whose variants it shows, as it was when it was
made. Nothing that leaves Sketch may name somebody who has gone since, so each
answer is held against the accounts there are now, by the rules of the page
itself (`sharing.credited`): what somebody whose account is disabled made is
left out until it is enabled again, and a variant the owner adopted from
somebody deleted is by "Deleted user".
"""

import datetime
import json
import re
import time

from frappe.utils import now_datetime

from sketch import sharing

#: Somebody's folder in an option's value, an address, a file or a sentence.
FOLDER = re.compile(r"@([a-z0-9-]+)/")

#: An option of somebody's in an address (`?v=<set>.@<username>/<option>`).
PICK = re.compile(r"[\w-]+\.@([a-z0-9-]+)/[\w-]*")

#: What names somebody in the other texts of a map. Not every `@…/` there does: a package is written so too.
SURE = re.compile(PICK.pattern + r"|variants/@([a-z0-9-]+)/")

#: What a map has per option or state, by the key they name.
LOOKS = ("pics", "parts", "copies", "photos")


def names(recording: dict) -> set[str]:
	"""Every username the map can name."""
	authors = {option["author"] for one in recording["sets"] for option in one["options"]}
	said = json.dumps([recording["screens"], recording["flows"], recording["problems"]])
	sure = {who for pair in SURE.findall(said) for who in pair}
	return ({*authors, *sure} - {""}) | _folders([recording["sets"], recording["states"]])


def current(recording: dict, stamp: str) -> dict:
	"""The map without those who have gone since `stamp`, when it was made. The same one when nobody has."""
	every = names(recording) - {sharing.DELETED_AUTHOR}
	made = now_datetime() - datetime.timedelta(seconds=time.time() - int(stamp) / 1e9)
	accounts = sharing.holders(every)
	deleted = {
		who
		for who in every
		if not sharing.is_deleted_folder(who) and not sharing.belongs(who, made, accounts)
	}
	gone = deleted | (every - sharing.people(every - deleted).keys())
	if not gone:
		return recording

	sets = []
	for one in recording["sets"]:
		options = [kept for option in one["options"] if (kept := _option(option, gone, deleted))]
		if options and not _folders([value for key, value in one.items() if key != "options"]) & gone:
			sets.append({**one, "options": options})
	there = {(one["id"], option["value"]) for one in sets for option in one["options"]}
	states = [
		state
		for state in recording["states"]
		if not _folders(state) & gone and ("set" not in state or (state["set"], state["of"]) in there)
	]
	shown = {**recording, "sets": sets, "states": states}
	for part in ("screens", "flows"):
		# A screen and a step stay: they are the owner's, and open without that option.
		shown[part] = _unnamed(recording[part], gone)
	shown["problems"] = [said for said in recording["problems"] if not _folders(said) & gone]
	left_out = _pics(recording) - _pics(shown)
	for part in LOOKS:
		shown[part] = {key: value for key, value in recording[part].items() if key not in left_out}
	return shown


def _option(option: dict, gone: set[str], deleted: set[str]) -> dict | None:
	"""The option as it may be shown, None when it may not."""
	if option["author"] in deleted and not _folders(option["value"]):
		# Adopted, so it is the owner's to keep.
		option = {**option, "author": sharing.DELETED_AUTHOR, "from": ""}
	if option["author"] in gone or _folders([option["value"], option["path"]]) & gone:
		return None
	return {**option, "from": ""} if _folders(option["from"]) & gone else option


def _unnamed(value, gone: set[str]):
	"""`value` without the options of those people in any address in it."""
	if isinstance(value, str):
		return PICK.sub(lambda found: "" if found[1] in gone else found[0], value)
	if isinstance(value, dict):
		return {key: _unnamed(one, gone) for key, one in value.items()}
	return [_unnamed(one, gone) for one in value] if isinstance(value, list) else value


def _pics(recording: dict) -> set[str]:
	options = [option for one in recording["sets"] for option in one["options"]]
	return {view["pic"] for view in [*options, *recording["states"]]}


def _folders(value) -> set[str]:
	"""The people whose folders are named anywhere in `value`."""
	if isinstance(value, str):
		return set(FOLDER.findall(value))
	if isinstance(value, dict):
		value = value.values()
	return set().union(*map(_folders, value)) if hasattr(value, "__iter__") else set()
