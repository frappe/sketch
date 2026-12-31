# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The map of a Prototype: what is kept of a recording, who may read it, and when it is made again.

`TestMapClean` is the gate: a recording comes out of a page that ran a
stranger's code, so only what `map_recording.clean` recognises is kept.
`TestMapStore` is the disk, `TestMapState` is when a recording is due and who
may ask for one, `TestMapAccess` is the door, and `TestMapRecording` makes one
real recording. Only the last two need a server, checkd or a Runtime.
"""

import base64
import gzip
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, set_user
from PIL import Image

from sketch import (
	access,
	checkd,
	email_invites,
	map_recording,
	map_views,
	maps,
	organisation,
	prototype_files,
	sharing,
	versions,
	viewer_api,
)
from sketch.mcp import tools
from sketch.tests import utils

WEBP = b"RIFF\x1a\x00\x00\x00WEBPVP8L\x0d\x00\x00\x00\x2f\x00\x00\x00\x10\x07\x10\x11\x11\x88\x88\xfe\x07\x00"
PICTURE = base64.b64encode(WEBP).decode()
#: A bundle of stills. Nothing on this side reads one.
COPIES = base64.b64encode(b"stills").decode()
FILES = {**{f"{number}-s": PICTURE for number in range(3)}, "0-c": COPIES}

TREE = {"src/App.vue": "<template><h1>hello</h1></template>\n"}


def listed(rows) -> str:
	"""What is on a picture, as checkd sends it."""
	return base64.b64encode(json.dumps(rows).encode()).decode()


def screen(key: str, **more) -> dict:
	return {
		"id": key,
		"name": key.title(),
		"route": f"/{key}",
		"path": f"/{key}",
		"area": "",
		"parent": "",
		"linked": True,
		**more,
	}


def step(name: str, at: str = "home", **more) -> dict:
	return {"name": name, "label": "", "screen": at, "path": f"/{at}", "do": [{"click": "=Go"}], **more}


def recorded(**more) -> dict:
	"""checkd's answer to POST /record: two screens and one flow with a decision."""
	return {
		"status": "ok",
		"errors": [],
		"files": FILES,
		"map": {
			"v": 1,
			"size": {"w": 1280, "h": 800},
			"theme": "",
			"home": "home",
			"screens": [screen("home"), screen("request", parent="home")],
			"areas": [{"name": "Leave", "ids": ["home", "request"]}],
			"links": [["home", "request"]],
			"flows": [
				{
					"id": "answer",
					"name": "Answer a request",
					"source": "found",
					"main": 2,
					"steps": [
						step("Opens it"),
						step("Approved", at="request"),
						step("Rejected", at="request"),
					],
					"forks": [
						{
							"after": 0,
							"question": "Approve or reject?",
							"first": "Approve",
							"paths": [{"label": "Reject", "from": 2, "count": 1}],
						}
					],
				}
			],
			"problems": [],
			"pics": {"home": [0, 1], "request": [2, 2], "flow:answer:0": [0, 1]},
			"copies": {"home": [0, 0]},
			**more,
		},
	}


def option(value: str, at: str = "var:row-a1b2", **more) -> dict:
	texts = {"value": value, "label": value.title(), "author": "", "isDefault": value == "card", "from": ""}
	return {**texts, "pic": f"{at}:{value}", "path": f"/home?v=row.{value}", **more}


def variants(**more) -> dict:
	"""A set, as the recorder lists it."""
	about = {
		"id": "var:row-a1b2",
		"key": "row",
		"name": "Row",
		"file": "src/Row.vue",
		"page": "/home",
		"screen": "home",
		"under": "",
	}
	return {
		**about,
		"part": [244, 159, 636, 167],
		"options": [option("card", part=[244, 159, 636, 144]), option("line", part=["a"])],
		**more,
	}


def look(value: str, at: str = "home", **more) -> dict:
	about = {
		"screen": at,
		"kind": "state",
		"name": "Data",
		"key": "data",
		"option": value.title(),
		"app": False,
	}
	return {**about, "pic": f"st:{at}:data:{value}", "path": f"/{at}?s=data.{value}", **more}


class TestMapClean(IntegrationTestCase):
	"""What is kept of an answer that a Prototype's own page put together."""

	def clean(self, **more) -> dict:
		return map_recording.clean(recorded(**more)["map"], map_recording.pictures(FILES))

	def test_a_recording_comes_through_whole(self):
		kept = self.clean()

		self.assertEqual([s["id"] for s in kept["screens"]], ["home", "request"])
		self.assertEqual(kept["links"], [["home", "request"]])
		self.assertEqual(kept["pics"], {"home": [0, 1], "request": [2, 2], "flow:answer:0": [0, 1]})
		flow = kept["flows"][0]
		self.assertEqual([s["name"] for s in flow["steps"]], ["Opens it", "Approved", "Rejected"])
		self.assertEqual(flow["forks"][0]["paths"], [{"label": "Reject", "from": 2, "count": 1}])

	def test_what_it_does_not_know_is_not_kept(self):
		kept = self.clean(evil="<script>", screens=[screen("home", onclick="x")])

		self.assertNotIn("evil", kept)
		self.assertNotIn("onclick", kept["screens"][0])
		self.assertNotIn("do", kept["flows"][0]["steps"][0])

	def test_an_id_that_is_not_an_id_is_dropped_with_all_that_names_it(self):
		kept = self.clean(
			screens=[screen("home"), screen("../../etc"), screen("Home"), screen("home")],
			links=[["home", "../../etc"], ["home", "home"], ["home"], "x"],
			areas=[{"name": "A", "ids": ["home", "../../etc", 4]}, {"name": "B", "ids": ["gone"]}],
		)

		self.assertEqual([s["id"] for s in kept["screens"]], ["home"])
		self.assertEqual(kept["links"], [["home", "home"]])
		self.assertEqual(kept["areas"], [{"name": "A", "ids": ["home"]}])

	def test_a_fork_that_points_outside_its_steps_is_dropped(self):
		bad = [
			{"after": 0, "paths": [{"label": "x", "from": start, "count": count}]}
			for start, count in ((2, 9), (0, 1), (-1, 1), (3, 1))
		]
		bad.append({"after": 7, "paths": [{"label": "x", "from": 2, "count": 1}]})
		flow = {**recorded()["map"]["flows"][0], "forks": bad}

		self.assertEqual(self.clean(flows=[flow])["flows"][0]["forks"], [])

	def test_a_step_has_one_decision_after_it(self):
		flow = recorded()["map"]["flows"][0]
		(kept,) = self.clean(flows=[{**flow, "forks": flow["forks"] * 2}])["flows"]
		self.assertEqual(len(kept["forks"]), 1)

	def test_a_way_that_only_goes_back_has_no_steps(self):
		fork = {
			"after": 1,
			"question": "Sure?",
			"first": "Yes",
			"paths": [{"label": "No", "from": 3, "count": 0, "back": 0}],
		}
		flow = {**recorded()["map"]["flows"][0], "forks": [fork]}

		self.assertEqual(self.clean(flows=[flow])["flows"][0]["forks"][0]["paths"][0]["back"], 0)

	def test_the_place_to_press_is_five_whole_numbers_or_nothing(self):
		steps = [
			step("a", at=None) | {"at": {"x": 1.6, "y": 2, "w": 3, "h": 4, "r": 5}},
			step("b") | {"at": {"x": "1"}},
			step("c") | {"at": 7},
		]
		flow = {**recorded()["map"]["flows"][0], "steps": steps, "main": 3, "forks": []}
		kept = self.clean(flows=[flow])["flows"][0]["steps"]

		self.assertEqual(kept[0]["at"], {"x": 1, "y": 2, "w": 3, "h": 4, "r": 5})
		self.assertNotIn("at", kept[1])
		self.assertNotIn("at", kept[2])

	def test_a_picture_nobody_sent_is_not_named(self):
		kept = self.clean(
			pics={"home": [0, 9], "request": [True, 1], "flow:answer:0": [0, 1], "other": [0, 1]}
		)

		self.assertEqual(kept["pics"], {"flow:answer:0": [0, 1]})

	def test_a_still_is_named_only_with_its_picture_and_the_bundle_it_is_in(self):
		copies = {"home": [0, 4], "request": [1, 0], "flow:answer:0": [0, -1], "gone": [0, 1]}

		self.assertEqual(self.clean(copies=copies)["copies"], {"home": [0, 4]})
		self.assertEqual(self.clean(copies={"home": [0], "request": "0"})["copies"], {})
		self.assertEqual(self.clean(copies=[1])["copies"], {})

	def test_a_large_picture_is_named_only_with_its_page_and_when_it_was_sent(self):
		photos = {"home": [3, 4], "request": [3, 9], "gone": [3, 3]}
		answer = recorded(photos=photos)
		kept = map_recording.clean(answer["map"], {**FILES, "3-l": WEBP, "4-l": WEBP})

		self.assertEqual(kept["photos"], {"home": [3, 4]})
		self.assertTrue({"3-l", "4-l"} <= map_recording.used(kept))

	def test_options_and_states_come_through_with_their_pictures_or_with_a_reason(self):
		of = look("empty", pic="st:row-a1b2:line:data:empty", set="var:row-a1b2", of="line")
		kept = map_recording.clean(
			{
				**recorded()["map"],
				"sets": [variants()],
				"states": [
					look("empty", kind="role", app=True, reason="same"),
					look("late", why="Looks the same as the default", reason="same"),
					look("odd", why="It broke", reason=["same"]),
					of,
				],
				"pics": {"home": [0, 1], "var:row-a1b2:card": [2, 2], "st:home:data:empty": [0, 1]},
				"parts": {"var:row-a1b2:card": [2, 2], "var:row-a1b2:line": [2, 2], "home": [2, 2]},
			},
			{**map_recording.pictures(FILES), "2-p": WEBP},
		)

		(row,) = kept["sets"]
		self.assertEqual((row["screen"], row["part"]), ("home", [244, 159, 636, 167]))
		self.assertEqual([o.get("part") for o in row["options"]], [[244, 159, 636, 144], None])
		self.assertEqual([o.get("why") for o in row["options"]], [None, "There was no time left to draw it."])
		self.assertEqual(
			[s.get("why") for s in kept["states"]],
			[None, "Looks the same as the default", "It broke", "There was no time left to draw it."],
		)
		self.assertEqual([s.get("reason") for s in kept["states"]], [None, "same", None, None])
		self.assertEqual((kept["states"][0]["kind"], kept["states"][0]["app"]), ("role", True))
		self.assertEqual((kept["states"][3]["set"], kept["states"][3]["of"]), ("var:row-a1b2", "line"))
		self.assertEqual(kept["parts"], {"var:row-a1b2:card": [2, 2]})
		self.assertEqual(
			map_recording.clean({**kept, "v": 1}, {**map_recording.pictures(FILES), "2-p": WEBP}), kept
		)

	def test_the_corners_of_a_card_are_four_whole_numbers_and_need_its_box(self):
		at = [244, 159, 636, 144]
		given = {
			"round": {"part": at, "card": [16, 16, 0, 4]},
			"square": {"part": at, "card": [0, 0, 0, 0]},
			"no-box": {"card": [16, 16, 16, 16]},
			"three": {"part": at, "card": [16, 16, 16]},
			"words": {"part": at, "card": ["16px", 16, 16, 16]},
			"huge": {"part": at, "card": [10**9, 0, 0, 0]},
			"yes": {"part": at, "card": True},
		}
		kept = self.clean(sets=[variants(options=[option(value, **more) for value, more in given.items()])])

		self.assertEqual(
			{o["value"]: o["card"] for o in kept["sets"][0]["options"] if "card" in o},
			{"round": [16, 16, 0, 4], "square": [0, 0, 0, 0]},
		)

	def test_what_is_still_to_come_has_no_reason_yet(self):
		kept = self.clean(sets=[variants()], pending=True)

		self.assertTrue(kept["pending"])
		self.assertNotIn("why", kept["sets"][0]["options"][0])
		self.assertNotIn("pending", self.clean(sets=[variants()], pending="yes"))

	def test_one_the_time_ran_out_on_says_so(self):
		self.assertIs(self.clean(unfinished=True)["unfinished"], True)
		self.assertNotIn("unfinished", self.clean(unfinished="yes"))

	def test_a_set_or_a_state_that_is_not_one_is_dropped(self):
		sets = [
			variants(id="var:../x"),
			variants(id=["var:row-a1b2"]),
			variants(
				options=[
					option("card", at="home"),
					option("card", at="var:other"),
					option("line", pic=7),
					option("line", onclick="x"),
					option("line"),
				]
			),
			variants(),
			variants(id="var:none-a1b2", options="x"),
			variants(
				id="var:wide-a1b2",
				screen="gone",
				part=[0, 0, -4, 9],
				options=[option("card", at="var:wide-a1b2", why=5)],
			),
			4,
		]
		states = [
			look("empty"),
			look("empty"),
			look("a", pic="home"),
			look("b", pic="st:<script>"),
			look("c", "gone"),
			look("d", set="var:row-a1b2", of="gone"),
			look("e", set={}, of=[]),
			None,
		]
		kept = self.clean(sets=sets, states=states, parts=[1], html="<b>")

		self.assertEqual([one["id"] for one in kept["sets"]], ["var:row-a1b2", "var:wide-a1b2"])
		self.assertEqual([o["value"] for o in kept["sets"][0]["options"]], ["line"])
		self.assertNotIn("onclick", kept["sets"][0]["options"][0])
		self.assertEqual((kept["sets"][1]["screen"], kept["sets"][1]["part"]), ("", None))
		self.assertEqual(
			[(s["pic"], s["screen"]) for s in kept["states"]],
			[("st:home:data:empty", "home"), ("st:gone:data:c", "")],
		)
		self.assertEqual(kept["parts"], {})

	def test_nonsense_of_every_shape_is_an_empty_map(self):
		for raw in (
			{},
			{
				"screens": "x",
				"areas": 4,
				"links": {},
				"flows": [1, None],
				"pics": [],
				"problems": {},
				"size": [],
				"sets": 3,
				"states": {},
				"parts": 1,
			},
		):
			kept = map_recording.clean(raw, {})
			self.assertEqual((kept["sets"], kept["states"], kept["parts"]), ([], [], {}))
			self.assertEqual((kept["screens"], kept["flows"], kept["links"], kept["pics"]), ([], [], [], {}))

	def test_half_an_emoji_is_dropped(self):
		found = self.clean(screens=[screen("home", name="\udc00Home \ud83d")])
		self.assertEqual(found["screens"][0]["name"], "Home ")

	def test_long_words_are_cut(self):
		kept = self.clean(screens=[screen("home", name="x" * 5000, path="y" * 5000)])

		self.assertEqual(len(kept["screens"][0]["name"]), 120)
		self.assertEqual(len(kept["screens"][0]["path"]), 500)

	def test_only_a_webp_is_a_picture(self):
		page = base64.b64encode(b"<script>alert(1)</script>").decode()
		given = {
			"0-s": PICTURE,
			"1-s": page,
			"2-s": "not base64!",
			"../x-s": PICTURE,
			"3-m": PICTURE,
			"4-s": 5,
		}

		self.assertEqual(map_recording.pictures(given), {"0-s": WEBP})
		self.assertEqual(map_recording.pictures([1]), {})

	def test_a_bundle_of_stills_is_kept_up_to_a_size(self):
		huge = base64.b64encode(b"x" * (map_recording.MAX_COPIES + 1)).decode()

		self.assertEqual(
			map_recording.pictures({"0-c": COPIES, "1-c": huge, "2-c": "not base64!"}), {"0-c": b"stills"}
		)

	def test_what_is_on_a_picture_is_built_again_from_what_it_should_be(self):
		good = ["0.1", 8, 16, 64, 24, "button", "Save", ""]
		rows = [
			good,
			["0.1<b>", *good[1:]],
			["0.2", -1, *good[2:]],
			good[:5],
			"no",
			[*good[:6], "x" * 200, 5],
		]
		kept = map_recording.pictures(
			{"0-e": listed(rows), "1-e": listed({}), "2-e": "not base64!", "3-e": 7}
		)

		self.assertEqual(kept.keys(), {"0-e"})
		self.assertEqual(json.loads(kept["0-e"]), [good, [*good[:6], "x" * 80, ""]])


def lists_of(name: str, stamp: str) -> dict:
	"""What is on the pictures of a recording, by the number of the picture."""
	with gzip.open(maps.file_path(name, stamp, maps.LISTS), "rt", encoding="utf-8") as handle:
		return json.load(handle)


class MapCase(IntegrationTestCase):
	"""One account with one Prototype per test."""

	suffix = ""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.user = utils.make_user(cls.suffix, f"d2t{cls.suffix}")
		cls.addClassCleanup(utils.drop_user, cls.user)

	def setUp(self):
		self.doc = utils.make_prototype(self.user, "d2t-map", files=TREE)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		frappe.cache().delete_keys("sketch-throttle")
		self.addCleanup(frappe.cache().delete_keys, "sketch-throttle")

	def store(self) -> str:
		return maps.store(self.doc.name, recorded(), maps.revision(self.doc.name))

	def touch(self) -> None:
		prototype_files.write_files(
			self.doc.name, [{"path": "src/App.vue", "content": f"<!-- {time.time_ns()} -->"}]
		)


class TestMapStore(MapCase):
	suffix = "mapstore"

	def test_a_recording_is_a_folder_of_its_own(self):
		stamp = self.store()

		with open(maps.file_path(self.doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			self.assertEqual(json.load(handle)["home"], "home")
		with open(maps.file_path(self.doc.name, stamp, "1-s.webp"), "rb") as handle:
			self.assertEqual(handle.read(), WEBP)

	def test_what_is_on_the_pictures_is_kept_together_for_as_long_as_they_are(self):
		row = ["0.1", 8, 16, 64, 24, "button", "Spa\u00f1a", ""]
		stamp = maps.store(
			self.doc.name,
			{**recorded(), "files": {**FILES, "0-e": listed([row]), "9-e": listed([row])}},
			"rev",
		)

		self.assertEqual(lists_of(self.doc.name, stamp), {"0": [row]})
		again = map_views.store(self.doc.name, stamp, {"status": "error"})
		self.assertEqual(lists_of(self.doc.name, again), {"0": [row]})

	def test_the_map_before_stays_for_the_pages_that_show_it_and_older_ones_go(self):
		first, second, third = self.store(), self.store(), self.store()

		folders = [entry for entry in os.listdir(maps.map_dir(self.doc.name)) if entry.isdigit()]
		self.assertEqual(sorted(folders), [second, third])
		self.assertNotIn(first, folders)
		self.assertEqual(maps.meta(self.doc.name)["stamp"], third)

	def test_a_map_of_an_older_recorder_goes_at_once(self):
		with patch.object(map_recording, "RECORDER", map_recording.RECORDER - 1):
			self.store()
			self.store()
		stamp = self.store()

		folders = [entry for entry in os.listdir(maps.map_dir(self.doc.name)) if entry.isdigit()]
		self.assertEqual((folders, maps.meta(self.doc.name)["before"]), ([stamp], None))

	def folders(self) -> list[str]:
		folder = maps.map_dir(self.doc.name)
		return (
			sorted(entry for entry in os.listdir(folder) if entry.isdigit()) if os.path.isdir(folder) else []
		)

	def trim_after(self, seconds: int) -> None:
		"""The hourly job, for this Prototype alone, `seconds` from now."""
		now = time.time()
		with (
			patch.object(maps.time, "time", return_value=now + seconds),
			patch.object(maps.os, "listdir", side_effect=self.only_this(os.listdir)),
		):
			maps.trim()

	def only_this(self, listdir):
		root = os.path.dirname(maps.map_dir(self.doc.name))
		return lambda folder: [self.doc.name] if folder == root else listdir(folder)

	def test_the_map_before_goes_an_hour_after_the_one_that_took_its_place(self):
		before, now = self.store(), self.store()

		self.trim_after(maps.REPLACED_FOR - 60)
		self.assertEqual(self.folders(), [before, now])
		self.trim_after(maps.REPLACED_FOR + 60)
		self.assertEqual(self.folders(), [now])
		self.assertEqual(maps.state(self.doc.name)["state"], "fresh")

	def test_no_map_goes_while_a_recording_may_still_use_it(self):
		both = [self.store(), self.store()]

		for module in (maps, map_views):
			with patch.object(module, "recording", return_value=True):
				self.trim_after(maps.KEPT_FRESH + 60)
			self.assertEqual(self.folders(), both)

	def test_a_map_nobody_opens_goes_and_the_next_visit_makes_one(self):
		self.store()
		maps._note_opened(self.doc.name)
		later = time.time() + 10 * 24 * 3600
		os.utime(os.path.join(maps.map_dir(self.doc.name), maps.OPENED), (later, later))

		self.trim_after(maps.KEPT_FRESH + 60)
		self.assertEqual(len(self.folders()), 1)
		self.trim_after(maps.KEPT_FRESH + 10 * 24 * 3600 + 60)
		self.assertFalse(os.path.exists(maps.map_dir(self.doc.name)))
		self.assertEqual(maps.state(self.doc.name)["state"], "missing")

	def test_a_map_that_was_never_opened_stays_as_long_from_its_recording(self):
		self.store()

		self.trim_after(maps.KEPT_FRESH - 60)
		self.assertEqual(len(self.folders()), 1)
		self.trim_after(maps.KEPT_FRESH + 60)
		self.assertEqual(self.folders(), [])

	def test_a_recording_with_no_screen_is_not_a_map(self):
		self.assertEqual(maps.store(self.doc.name, recorded(screens=[]), "rev"), "")
		self.assertEqual(maps.meta(self.doc.name), {})

	def test_only_the_names_it_writes_are_files(self):
		for stamp, name in (
			("1", "map.json"),
			("..", "map.json"),
			("1" * 19, "meta.json"),
			("1" * 19, "../meta.json"),
			("1" * 19, "plan.json"),
			("1" * 19, "1-x.webp"),
			("1" * 19, "1-s.png"),
			("1" * 19, "1-s.json"),
			("1" * 19, "1-e.webp"),
			("1" * 19, "1-e.gz"),
		):
			self.assertIsNone(maps.file_path(self.doc.name, stamp, name))

	def test_a_deleted_prototype_takes_its_map_along(self):
		self.store()
		utils.drop_prototype(self.doc.name)

		self.assertFalse(os.path.exists(maps.map_dir(self.doc.name)))


class TestMapState(MapCase):
	suffix = "mapstate"

	def state(self) -> str:
		return maps.state(self.doc.name)["state"]

	def test_missing_then_fresh_then_stale(self):
		self.assertEqual(self.state(), "missing")
		self.store()
		self.assertEqual(self.state(), "fresh")
		self.touch()
		self.assertEqual(self.state(), "stale")

	def test_a_map_of_an_older_recorder_is_stale(self):
		self.store()
		with patch.object(map_recording, "RECORDER", map_recording.RECORDER + 1):
			self.assertEqual(self.state(), "stale")

	def test_clearing_the_notes_leaves_the_map_fresh(self):
		self.store()
		frappe.db.set_value("Sketch Prototype", self.doc.name, "annotations_epoch", 3)

		self.assertEqual(self.state(), "fresh")

	def record(self, answer: dict) -> dict:
		with patch.object(checkd, "record", return_value=answer):
			maps.record(self.doc.name)
		return maps.state(self.doc.name)

	def test_a_prototype_that_does_not_open_failed_until_it_changes(self):
		now = self.record(
			{"status": "compile-failed", "errors": [{"file": "src/App.vue", "message": "no closing tag"}]}
		)
		self.assertEqual((now["state"], now["error"]), ("failed", "src/App.vue: no closing tag"))

		self.touch()
		self.assertEqual(self.state(), "missing")

	def test_a_failure_keeps_the_map_there_was(self):
		stamp = self.store()
		self.touch()
		now = self.record({"status": "boot-failed", "errors": []})

		self.assertEqual((now["state"], now["stamp"]), ("failed", stamp))

	def test_a_busy_service_is_no_failure(self):
		self.addCleanup(frappe.cache().delete_value, maps._busy_key(self.doc.name))
		now = self.record({"status": "busy", "errors": []})

		self.assertEqual((now["state"], now["recording"]), ("missing", True))

	def test_a_failure_is_not_for_ever(self):
		self.record({"status": "boot-failed", "errors": []})
		self.assertEqual(self.state(), "failed")

		with patch.object(map_recording, "RECORDER", map_recording.RECORDER + 1):
			self.assertEqual(self.state(), "missing")
		maps._save_meta(self.doc.name, failed_at=int(time.time()) - maps.FAILED_FOR - 1)
		self.assertEqual(self.state(), "missing")

	def test_a_map_without_all_its_pictures_is_made_again_later(self):
		self.record(recorded(unfinished=True))
		self.assertEqual(self.state(), "fresh")

		maps._save_meta(self.doc.name, unfinished=int(time.time()) - maps.UNFINISHED_FOR - 1)
		self.assertEqual(self.state(), "stale")
		self.record(recorded())
		self.assertEqual(maps.meta(self.doc.name)["unfinished"], 0)

	def test_a_map_that_cannot_be_saved_says_so_and_leaves_nothing(self):
		with (
			patch.object(json, "dump", side_effect=OSError("disk full")),
			patch.object(maps, "_save_meta") as save,
		):
			with patch.object(checkd, "record", return_value=recorded()):
				self.assertEqual(maps.record(self.doc.name), "")
		self.assertIn("could not be saved", save.call_args.kwargs["error"])
		self.assertEqual([entry for entry in os.listdir(maps.map_dir(self.doc.name)) if entry.isdigit()], [])

	def test_a_commit_while_it_records_is_recorded_after(self):
		self.addCleanup(frappe.cache().delete_value, maps._again_key(self.doc.name))
		trees = []

		def slow(doc):
			trees.append(maps.revision(doc.name))
			if len(trees) == 1:
				self.touch()
				with patch.object(maps, "recording", return_value=True):
					maps.changed(doc.name)
			return recorded()

		maps._note_opened(self.doc.name)
		with patch.object(checkd, "record", side_effect=slow):
			maps.record(self.doc.name)
		self.assertEqual(len(set(trees)), 2)
		self.assertEqual(self.state(), "fresh")

	def test_a_prototype_deleted_while_it_records_leaves_nothing(self):
		def deleted(doc):
			prototype_files.delete_tree(doc.name)
			maps.forget(doc.name)
			return recorded()

		with patch.object(checkd, "record", side_effect=deleted):
			self.assertEqual(maps.record(self.doc.name), "")
		self.assertFalse(os.path.exists(maps.map_dir(self.doc.name)))

	def test_a_recording_whose_files_are_gone_is_missing(self):
		stamp = self.store()
		os.remove(maps.file_path(self.doc.name, stamp, maps.MAP))

		now = maps.state(self.doc.name)
		self.assertEqual((now["state"], now["stamp"]), ("missing", ""))

	def test_an_account_has_one_recording_at_a_time(self):
		other = utils.make_prototype(self.user, "d2t-map-second", files=TREE)
		self.addCleanup(utils.drop_prototype, other.name)
		with (
			patch.object(maps, "recording", side_effect=lambda name: name == self.doc.name),
			patch.object(frappe, "enqueue") as enqueue,
		):
			frappe.cache().set_value(maps._owner_key(self.doc.owner), self.doc.name, expires_in_sec=60)
			self.addCleanup(frappe.cache().delete_value, maps._owner_key(self.doc.owner))
			self.assertTrue(maps.request_refresh(other.name))
		enqueue.assert_not_called()

	def test_checkd_down_or_without_recordings_is_busy(self):
		with patch.object(checkd, "URL", "http://127.0.0.1:1/check"):
			self.assertEqual(checkd.record(self.doc)["status"], "busy")

	def test_a_stranger_gets_the_first_map_made_and_no_other(self):
		with patch.object(maps, "request_refresh", return_value=True) as ask:
			self.assertTrue(maps.opened(self.doc.name, may_refresh=False)["recording"])
			self.assertEqual(ask.call_count, 1)

			self.store()
			self.touch()
			self.assertFalse(maps.opened(self.doc.name, may_refresh=False)["recording"])
			self.assertEqual(ask.call_count, 1)

			maps.opened(self.doc.name, may_refresh=True)
			self.assertEqual(ask.call_count, 2)

	def test_a_stranger_gets_the_first_map_of_a_newer_recorder_too(self):
		with patch.object(map_recording, "RECORDER", map_recording.RECORDER - 1):
			stamp = self.store()
		with patch.object(maps, "request_refresh", return_value=True) as ask:
			now = maps.opened(self.doc.name, may_refresh=False)
			# The one there is stays on show meanwhile.
			self.assertEqual((now["stamp"], now["recording"], ask.call_count), (stamp, True, 1))

			self.store()
			self.assertFalse(maps.opened(self.doc.name, may_refresh=False)["recording"])
			self.assertEqual(ask.call_count, 1)

	def test_nobody_asks_again_for_one_that_failed(self):
		self.record({"status": "boot-failed", "errors": []})
		with patch.object(maps, "request_refresh") as ask:
			maps.opened(self.doc.name, may_refresh=True)
		ask.assert_not_called()

	def test_one_account_queues_a_bounded_number(self):
		with patch.object(maps, "recording", return_value=False), patch.object(frappe, "enqueue") as enqueue:
			answers = [maps.request_refresh(self.doc.name) for _ in range(maps.RECORDINGS_PER_ACCOUNT + 3)]

		self.assertEqual(enqueue.call_count, maps.RECORDINGS_PER_ACCOUNT)
		self.assertEqual(answers[-3:], [False] * 3)

	def test_visitors_share_one_line_and_leave_the_owner_theirs(self):
		other = utils.make_prototype(self.user, "d2t-map-second", files=TREE)
		self.addCleanup(utils.drop_prototype, other.name)
		visitors = maps._owner_key(maps.VISITORS)
		self.addCleanup(frappe.cache().delete_value, visitors)
		self.addCleanup(frappe.cache().delete_value, maps._owner_key(self.doc.owner))
		with patch.object(maps, "recording", return_value=False), patch.object(frappe, "enqueue") as enqueue:
			self.assertTrue(maps.opened(self.doc.name, may_refresh=False)["recording"])
			self.assertEqual(frappe.cache().get_value(visitors), self.doc.name)

			with patch.object(maps, "recording", side_effect=lambda name: name == self.doc.name):
				self.assertTrue(maps.opened(other.name, may_refresh=False)["recording"])
				self.assertEqual(enqueue.call_count, 1)
				maps.opened(other.name, may_refresh=True)
				self.assertEqual(enqueue.call_count, 2)

			for _ in range(maps.RECORDINGS_PER_ACCOUNT + 3):
				maps.request_refresh(self.doc.name, visitor=True)
			self.assertFalse(maps.request_refresh(self.doc.name, visitor=True))
			self.assertTrue(maps.request_refresh(self.doc.name))

		with patch.object(checkd, "record", return_value=recorded()):
			maps.record(self.doc.name)
		self.assertFalse(frappe.cache().get_value(visitors))

	def test_visitors_who_come_at_once_get_one_recording(self):
		others = [utils.make_prototype(self.user, f"d2t-map-crowd-{i}", files=TREE) for i in range(4)]
		for other in others:
			self.addCleanup(utils.drop_prototype, other.name)
		self.addCleanup(frappe.cache().delete_value, maps._owner_key(maps.VISITORS))
		site, queued, together = frappe.local.site, [], threading.Barrier(len(others))

		def visit(name):
			frappe.init(site)
			frappe.connect()
			try:
				together.wait()
				maps.request_refresh(name, after_commit=False, visitor=True)
			finally:
				frappe.destroy()

		def enqueue(*_, name, **__):
			time.sleep(0.05)
			queued.append(name)

		with (
			patch.object(maps, "recording", side_effect=lambda name: name in queued),
			patch.object(frappe, "enqueue", side_effect=enqueue),
			ThreadPoolExecutor(len(others)) as pool,
		):
			list(pool.map(visit, [other.name for other in others]))
		self.assertEqual(len(queued), 1)

	def publish(self):
		self.addCleanup(frappe.cache().delete_value, maps._opened_up_key(self.doc.name))
		self.addCleanup(frappe.cache().delete_value, maps._again_key(self.doc.name))
		self.doc.reload()
		self.doc.access = access.PUBLIC
		self.doc.save(ignore_permissions=True)

	def test_opening_up_keeps_only_a_map_of_the_tree_as_it_is(self):
		stamp = self.store()
		self.publish()
		self.assertEqual(maps.state(self.doc.name)["stamp"], stamp)

		self.doc.access = access.INVITED
		self.doc.save(ignore_permissions=True)
		self.touch()
		self.publish()
		self.assertEqual(maps.state(self.doc.name)["stamp"], "")
		self.assertFalse(os.path.exists(maps.file_path(self.doc.name, stamp, maps.MAP)))

	def test_opening_up_leaves_only_the_current_map_and_the_one_under_way_only_itself(self):
		def stamps():
			return [entry for entry in sorted(os.listdir(maps.map_dir(self.doc.name))) if entry.isdigit()]

		both = [self.store(), self.store()]
		self.assertEqual(stamps(), both)
		keep = maps._save_meta

		def opened_up_just_before(name, **changes):
			# One is written now and is not the current one yet.
			self.publish()
			self.assertEqual(len(stamps()), 2)
			self.assertEqual(stamps()[0], both[1])
			keep(name, **changes)

		with patch.object(maps, "_save_meta", side_effect=opened_up_just_before):
			third = self.store()
		self.assertEqual(stamps(), [third])

	def test_a_recording_from_before_opening_up_is_not_kept(self):
		def cleaned_meanwhile(_doc):
			if checkd.record.call_count == 1:
				self.touch()
				with patch.object(maps, "recording", return_value=True):
					self.publish()
			return recorded()

		with (
			patch.object(checkd, "record", side_effect=cleaned_meanwhile),
			patch.object(maps, "store", wraps=maps.store) as store,
		):
			self.assertTrue(maps.record(self.doc.name))
			self.assertEqual(checkd.record.call_count, 2)
		store.assert_called_once()
		self.assertEqual(self.state(), "fresh")

	def test_opening_up_forgets_a_map_whose_second_part_failed(self):
		stamp = self.store()
		maps._save_meta(self.doc.name, unfinished=int(time.time()))
		self.publish()
		self.assertEqual(maps.state(self.doc.name)["stamp"], "")
		self.assertFalse(os.path.exists(maps.file_path(self.doc.name, stamp, maps.MAP)))

	def test_opening_up_while_the_old_map_is_being_stored(self):
		keep, rev = maps._save_meta, maps.revision(self.doc.name)

		def opened_up_just_before(name, **changes):
			self.touch()
			self.publish()
			keep(name, **changes)

		with patch.object(maps, "_save_meta", side_effect=opened_up_just_before):
			self.assertEqual(maps.store(self.doc.name, recorded(), rev), "")
		self.assertEqual(maps.state(self.doc.name)["stamp"], "")
		self.assertFalse(maps.meta(self.doc.name))

	def test_a_reader_never_sees_the_address_the_browser_opened(self):
		def said(message, kind="checkd", file=None):
			return maps.failure({"errors": [{"kind": kind, "file": file, "message": message}]})

		stack = "page.evaluate: TypeError: routes is not iterable\n    at f (http://127.0.0.1:8000/x.js:1:2)"
		self.assertEqual(said(stack), "TypeError: routes is not iterable")
		self.assertEqual(
			said("page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:8000/u/a/b?exp=1&sig=abc"),
			"No screen of this prototype could be opened.",
		)
		self.assertEqual(
			said("no export named X", "compile", "src/App.vue"), "src/App.vue: no export named X"
		)

	def test_a_commit_records_again_only_a_map_somebody_uses(self):
		with patch.object(maps, "request_refresh") as ask:
			maps.changed(self.doc.name)
			ask.assert_not_called()

			maps._note_opened(self.doc.name)
			maps.changed(self.doc.name)
			ask.assert_called_once_with(self.doc.name)

			long_ago = time.time() - maps.KEPT_FRESH - 1
			os.utime(os.path.join(maps.map_dir(self.doc.name), maps.OPENED), (long_ago, long_ago))
			maps.changed(self.doc.name)
			self.assertEqual(ask.call_count, 1)

	def test_a_commit_with_written_flows_records_before_anyone_looks(self):
		prototype_files.write_files(
			self.doc.name, [{"path": "src/flows/ask.ts", "content": "export default {}"}]
		)
		with patch.object(maps, "request_refresh") as ask:
			maps.changed(self.doc.name)
		ask.assert_called_once_with(self.doc.name)

	def test_a_restore_is_a_change(self):
		with patch.object(maps, "changed") as changed, set_user(self.user):
			versions.note(self.doc.name, "src/App.vue", "modified")
			first = versions.commit(self.doc, "one")
			self.touch()
			versions.note(self.doc.name, "src/App.vue", "modified")
			versions.commit(self.doc, "two")
			versions.restore(self.doc, first.sequence)
		changed.assert_called_with(self.doc.name)

	def test_only_the_owner_and_editors_try_again(self):
		reader = utils.make_user("mapreader", "d2tmapreader")
		self.addCleanup(utils.drop_user, reader)
		frappe.db.set_value("Sketch Prototype", self.doc.name, "access", access.PUBLIC)
		self.record({"status": "boot-failed", "errors": []})

		with patch.object(maps, "request_refresh", return_value=True):
			for user in (reader, "Guest"):
				with set_user(user), self.assertRaises(frappe.PermissionError):
					viewer_api.record_map(self.doc.name)
			with set_user(self.user):
				now = viewer_api.record_map(self.doc.name)
		self.assertEqual((now["state"], now["recording"]), ("missing", True))


class TestMapAfterAnAction(MapCase):
	suffix = "mapaction"

	def test_what_somebody_changes_on_the_page_is_recorded_too(self):
		for prompt in ("Before", ""):
			self.touch()
			versions.note(self.doc.name, "src/App.vue", versions.MODIFIED)
			if prompt:
				versions.commit(self.doc, prompt)
		with patch.object(maps, "changed") as changed:
			version = versions.commit(self.doc, "Kept one", source="App", action=versions.KEPT_ONLY)
			changed.assert_called_once_with(self.doc.name)
			changed.reset_mock()
			versions.undo(self.doc, version.sequence, "Undid it")
			changed.assert_called_once_with(self.doc.name)


class TestMapSecondPart(MapCase):
	"""The options and states of a map, which follow its screens and flows."""

	suffix = "mapviews"

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.cache().delete_value, map_views._key(self.doc.name))
		queued = patch.object(frappe, "enqueue")
		self.enqueue = queued.start()
		self.addCleanup(queued.stop)

	def first(self) -> str:
		answer = {**recorded(sets=[variants()], states=[look("empty")], pending=True), "plan": {"next": 3}}
		with patch.object(checkd, "record", return_value=answer):
			return maps.record(self.doc.name)

	def second(self, answer: dict) -> str:
		with patch.object(checkd, "record_views", return_value=answer) as ask:
			stamp = map_views.record(self.doc.name)
		self.asked = ask.call_args
		return stamp

	def drawn(self, **more) -> dict:
		found = {
			"sets": [variants()],
			"states": [look("empty")],
			"pics": {"var:row-a1b2:card": [3, 3], "var:row-a1b2:line": [3, 3], "home": [3, 3]},
			"parts": {"var:row-a1b2:card": [3, 3]},
			"copies": {"var:row-a1b2:line": [4, 1], "home": [4, 0]},
			"photos": {"var:row-a1b2:card": [5, 5]},
		}
		return {
			"status": "ok",
			"errors": [],
			"map": {**found, **more},
			"files": {
				**{key: PICTURE for key in ("3-s", "3-p", "5-l")},
				"3-e": listed([["0", 1, 2, 3, 4, "b", "Card", ""]]),
				"4-c": COPIES,
			},
		}

	def map(self) -> dict:
		with open(
			maps.file_path(self.doc.name, maps.meta(self.doc.name)["stamp"], maps.MAP), encoding="utf-8"
		) as handle:
			return json.load(handle)

	def seen(self) -> tuple:
		now = maps.state(self.doc.name)
		return now["state"], now["recording"]

	def test_the_first_part_is_on_show_while_the_second_is_made(self):
		stamp = self.first()

		self.assertTrue(self.map()["pending"])
		self.assertEqual(self.seen(), ("fresh", True))
		self.assertEqual(self.enqueue.call_args.args, ("sketch.map_views.record",))
		self.assertIsNone(maps.file_path(self.doc.name, stamp, maps.PLAN))

		whole = self.second(self.drawn())
		self.assertEqual(self.asked.args[1], {"next": 3})
		self.assertNotEqual(whole, stamp)
		self.assertEqual(
			maps.state(self.doc.name), {"state": "fresh", "stamp": whole, "recording": False, "error": ""}
		)
		kept = self.map()
		self.assertNotIn("pending", kept)
		# What the first part drew is still what it drew.
		self.assertEqual(kept["pics"]["home"], [0, 1])
		self.assertEqual(
			(kept["pics"]["var:row-a1b2:line"], kept["parts"]), ([3, 3], {"var:row-a1b2:card": [3, 3]})
		)
		self.assertEqual(len(kept["flows"]), 1)
		self.assertEqual(kept["copies"], {"home": [0, 0], "var:row-a1b2:line": [4, 1]})
		self.assertEqual(kept["photos"], {"var:row-a1b2:card": [5, 5]})
		self.assertEqual(lists_of(self.doc.name, whole).keys(), {"3"})
		for kept_file in ("0-s.webp", "3-p.webp", "5-l.webp", "0-c.br", "4-c.br"):
			self.assertTrue(os.path.isfile(maps.file_path(self.doc.name, whole, kept_file)), kept_file)
		self.assertTrue(os.path.isfile(maps.file_path(self.doc.name, stamp, "0-s.webp")))

	def test_one_that_fails_costs_the_first_part_nothing(self):
		self.first()
		self.assertTrue(self.second({"status": "boot-failed", "errors": []}))

		kept = self.map()
		self.assertEqual((len(kept["screens"]), len(kept["flows"]), kept["pics"]["home"]), (2, 1, [0, 1]))
		self.assertTrue(all(o["why"] for o in kept["sets"][0]["options"]))
		self.assertEqual(self.seen(), ("fresh", False))
		maps._save_meta(self.doc.name, unfinished=int(time.time()) - maps.UNFINISHED_FOR - 1)
		self.assertEqual(self.seen(), ("stale", False))

	def test_a_change_keeps_the_options_as_they_were_until_they_are_drawn_again(self):
		self.first()
		line = {
			"isDefault": True,
			"part": [244, 159, 636, 100],
			"card": [8, 8, 0, 0],
			"live": True,
			"path": "/home?s=a.b&v=row.line",
		}
		states = [
			look("empty", live=True, path="/home?v=x.y&s=data.empty"),
			look("late", why="Looks the same", reason="same"),
		]
		self.second(
			self.drawn(
				sets=[variants(options=[option("card", isDefault=False), option("line", **line)])],
				states=states,
			)
		)
		self.touch()
		answer = recorded(
			sets=[{**variants(options=[option("line", isDefault=True), option("new")]), "part": None}],
			states=[look("empty")],
			pending=True,
		)
		with patch.object(checkd, "record", return_value={**answer, "plan": {"next": 3}}):
			stamp = maps.record(self.doc.name)

		kept = self.map()
		(row,) = kept["sets"]
		self.assertTrue(kept["pending"])
		self.assertEqual(
			(row["part"], [o["value"] for o in row["options"]]), ([244, 159, 636, 167], ["line", "new"])
		)
		self.assertEqual(row["options"][0], option("line", **line))
		self.assertEqual((kept["states"][0]["path"], kept["states"][0]["live"]), (states[0]["path"], True))
		self.assertEqual([s["pic"] for s in kept["states"]], ["st:home:data:empty", "st:home:data:late"])
		self.assertEqual(kept["states"][1]["reason"], "same")
		# Its number is not one of the pictures that are new.
		(number, _dark) = kept["pics"]["var:row-a1b2:line"]
		self.assertGreater(number, 2)
		self.assertTrue(os.path.isfile(maps.file_path(self.doc.name, stamp, f"{number}-s.webp")))
		(bundle, place) = kept["copies"]["var:row-a1b2:line"]
		self.assertGreater(bundle, 2)
		self.assertEqual(place, 1)
		self.assertTrue(os.path.isfile(maps.file_path(self.doc.name, stamp, f"{bundle}-c.br")))
		self.assertNotIn("var:row-a1b2:card", kept["pics"])
		self.assertNotIn("var:row-a1b2:new", kept["pics"])

		self.second(self.drawn(pics={"var:row-a1b2:card": [3, 3]}))
		pics = self.map()["pics"]
		self.assertEqual({key for key in pics if key.startswith("var:")}, {"var:row-a1b2:card"})
		self.assertEqual((pics["home"], pics["var:row-a1b2:card"]), ([0, 1], [3, 3]))

	def change(self, *options: dict, **more) -> list[dict]:
		"""What is on show of these once the first part of a recording of them is there."""
		self.touch()
		answer = recorded(**{"sets": [variants(options=[*options])], "pending": True, **more})
		with patch.object(checkd, "record", return_value={**answer, "plan": {"next": 3}}):
			maps.record(self.doc.name)
		return self.map()["sets"][0]["options"]

	def test_the_option_that_was_the_default_is_not_at_the_address_it_had(self):
		"""That one shows the new default. The new default is still at its own."""
		card, line = option("card", path="/home", live=True), option("line", live=True)
		self.first()
		self.second(self.drawn(sets=[variants(options=[card, line])]))
		now = (option("card", isDefault=False), option("line", isDefault=True, path="/home"))
		self.assertEqual(self.change(*now), [now[0], option("line", isDefault=True)])

	def test_what_is_inside_the_option_that_was_the_default_is_not_at_a_page_without_it(self):
		"""A set and a state inside "card", which the page opened on. It opens on "line" now, and shows neither."""

		def badge(*paths: str, **more) -> dict:
			at = "var:badge-c3d4"
			options = [
				option(value, at=at, isDefault=value == "one", path=path, **more)
				for value, path in zip(("one", "two"), paths, strict=True)
			]
			return variants(id=at, key="badge", name="Badge", part=None, options=options)

		def layout(first: str) -> dict:
			return variants(options=[option(value, isDefault=value == first) for value in ("card", "line")])

		other = variants(id="var:ask-e5f6", key="ask", part=None, under="In Ask")
		other["options"] = [option("a", at=other["id"], isDefault=True), option("b", at=other["id"])]
		moved = {**other, "options": [{**one, "isDefault": not one["isDefault"]} for one in other["options"]]}
		inside = {"set": "var:row-a1b2", "of": "card"}
		states = [look("busy", live=True, path="/home?s=load@row-card.busy", **inside)]
		self.first()
		sets = [layout("card"), badge("/home", "/home?v=badge.two", live=True), other]
		self.second(self.drawn(sets=sets, states=states))

		self.change(sets=[layout("line"), badge("/home", "/home?v=badge.two"), moved], states=[])
		kept = self.map()
		views = [*kept["sets"][1]["options"], *kept["states"]]
		self.assertEqual(
			[one["path"] for one in views],
			["/home?v=row.card", "/home?v=badge.two,row.card", "/home?s=load@row-card.busy&v=row.card"],
		)
		self.assertFalse(any("live" in one for one in views))

		# Back again, and the pages open on what is on the pictures.
		self.change(sets=[layout("card"), badge("/home", "/home?v=badge.two"), other], states=[])
		kept = self.map()
		self.assertEqual(
			[one["path"] for one in [*kept["sets"][1]["options"], *kept["states"]]],
			[one["path"] for one in views],
		)

	def test_what_was_on_a_page_that_is_at_another_address_now_is_there_too(self):
		own = {"set": "var:row-a1b2", "of": "card"}
		card, line = option("card", path="/home", live=True), option("line", live=True)
		states = [look("busy", live=True, **own), look("late", live=True, **own)]
		self.first()
		self.second(self.drawn(sets=[variants(options=[card, line])], states=states))

		at = {"screen": "desk", "page": "/desk"}
		now = [option("card", path="/desk"), option("line", path="/desk?v=row.line")]
		new = look("busy", path="/desk?s=data.busy", **{**own, "screen": "desk"})
		self.change(screens=[screen("desk")], sets=[variants(options=now, **at)], states=[new])
		kept = self.map()
		self.assertEqual(kept["sets"][0]["options"], now)
		self.assertEqual({key: kept["sets"][0][key] for key in at}, at)
		self.assertIn("var:row-a1b2:line", kept["pics"])
		# The other one is not listed yet, and there is no saying where it is.
		self.assertEqual(
			[(s["pic"], s["path"], "live" in s) for s in kept["states"]], [(new["pic"], new["path"], False)]
		)

	def test_an_address_the_screen_was_not_drawn_at_is_kept(self):
		"""`/home/7` of a page that takes an id: the route is there, though the screen's own address is another."""
		line = option("line", path="/home/7?v=row.line", live=True)
		self.first()
		self.second(self.drawn(sets=[variants(options=[option("card"), line])]))
		self.assertEqual(self.change(option("card"), option("line"))[1], line)

	def test_an_option_is_as_it_was_last_and_not_as_it_was_before_that(self):
		self.first()
		for options in ([option("line", why="No time", card=[8] * 4, part=[1, 2, 3, 4])], [option("line")]):
			self.second(self.drawn(sets=[variants(options=options)]))
			now = self.change(option("line"))
		self.assertEqual(now, [option("line")])

	def test_an_option_that_is_back_has_the_picture_it_had(self):
		self.first()
		self.second(self.drawn())
		self.change(option("line"))
		self.change(option("card"), option("line"))

		pics = self.map()["pics"]
		self.assertTrue({"var:row-a1b2:card", "var:row-a1b2:line"} <= set(pics))
		(number, _dark) = pics["var:row-a1b2:card"]
		self.assertEqual(
			lists_of(self.doc.name, maps.meta(self.doc.name)["stamp"])[str(number)][0][6], "Card"
		)
		self.assertEqual(self.map()["photos"].keys(), {"var:row-a1b2:card"})
		self.assertEqual(self.map()["parts"].keys(), {"var:row-a1b2:card"})

	def test_a_busy_service_is_asked_again_for_the_second_part_only(self):
		stamp = self.first()
		self.assertEqual(self.second({"status": "busy", "errors": []}), "")
		self.assertEqual(self.seen(), ("fresh", True))

		frappe.cache().delete_value(map_views._key(self.doc.name))
		self.assertEqual((self.seen(), maps.meta(self.doc.name)["stamp"]), (("stale", False), stamp))
		self.enqueue.reset_mock()
		self.assertTrue(maps.opened(self.doc.name, may_refresh=True)["recording"])
		self.assertEqual(self.enqueue.call_args.args, ("sketch.map_views.record",))

	def test_an_owner_who_keeps_asking_for_the_second_part_is_counted(self):
		self.first()
		self.addCleanup(frappe.cache().delete_value, maps._owner_key(self.doc.owner))
		self.enqueue.reset_mock()
		for _ in range(maps.RECORDINGS_PER_ACCOUNT + 3):
			frappe.cache().delete_value(map_views._key(self.doc.name))
			more = maps.opened(self.doc.name, may_refresh=True)["recording"]
		self.assertFalse(more)
		self.assertEqual(self.enqueue.call_count, maps.RECORDINGS_PER_ACCOUNT)

	def test_a_visitor_asks_again_for_the_second_part_and_for_no_new_recording(self):
		self.first()
		visitors = maps._owner_key(maps.VISITORS)
		self.addCleanup(frappe.cache().delete_value, visitors)
		# The job that was drawing it is gone.
		frappe.cache().delete_value(map_views._key(self.doc.name))
		self.enqueue.reset_mock()

		self.assertTrue(maps.opened(self.doc.name, may_refresh=False)["recording"])
		self.assertEqual(self.enqueue.call_args.args, ("sketch.map_views.record",))
		self.assertEqual(frappe.cache().get_value(visitors), self.doc.name)

		other = utils.make_prototype(self.user, "d2t-map-second", files=TREE)
		self.addCleanup(utils.drop_prototype, other.name)
		self.assertTrue(maps.opened(other.name, may_refresh=False)["recording"])
		self.assertEqual(self.enqueue.call_count, 1)

		for _ in range(maps.RECORDINGS_PER_ACCOUNT + 3):
			frappe.cache().delete_value(map_views._key(self.doc.name))
			more = maps.opened(self.doc.name, may_refresh=False)["recording"]
		self.assertFalse(more)
		self.assertEqual(self.enqueue.call_count, maps.RECORDINGS_PER_ACCOUNT)

		self.touch()
		self.enqueue.reset_mock()
		self.assertFalse(maps.opened(self.doc.name, may_refresh=False)["recording"])
		self.enqueue.assert_not_called()

	def test_it_steps_aside_for_the_others_and_is_queued_behind_them(self):
		self.first()
		self.enqueue.reset_mock()
		self.assertEqual(self.second({"status": "stopped", "errors": []}), "")
		self.assertEqual(self.enqueue.call_args.kwargs["aside"], 1)
		self.assertEqual(self.seen(), ("fresh", True))

		self.enqueue.reset_mock()
		with patch.object(checkd, "record_views", return_value={"status": "stopped", "errors": []}):
			map_views.record(self.doc.name, aside=map_views.STEPS_ASIDE)
		self.enqueue.assert_not_called()

		wanted = self.asked.args[2]
		with patch.object(map_views, "_others_wait", return_value=False):
			self.assertTrue(wanted())
		with patch.object(map_views, "_others_wait", return_value=True):
			self.assertFalse(wanted())

	def test_a_commit_ends_it_and_is_recorded_from_the_start(self):
		stamp = self.first()

		def slow(doc, plan, wanted):
			self.touch()
			self.assertFalse(wanted())
			return self.drawn()

		self.enqueue.reset_mock()
		with patch.object(checkd, "record_views", side_effect=slow):
			self.assertEqual(map_views.record(self.doc.name), "")
		self.assertEqual(maps.meta(self.doc.name)["stamp"], stamp)
		self.enqueue.assert_not_called()
		maps.opened(self.doc.name, may_refresh=True)
		self.assertEqual(self.enqueue.call_args.args, ("sketch.maps.record",))
		self.addCleanup(frappe.cache().delete_value, maps._owner_key(self.doc.owner))

	def test_a_service_that_is_down_is_busy(self):
		with patch.object(checkd, "URL", "http://127.0.0.1:1/check"):
			self.assertEqual(checkd.record_views(self.doc, {}, lambda: True)["status"], "busy")

	def test_the_map_from_before_both_parts_stays_for_the_pages_that_show_it(self):
		before = self.store()
		first = self.first()
		whole = self.second(self.drawn())

		folders = [entry for entry in os.listdir(maps.map_dir(self.doc.name)) if entry.isdigit()]
		self.assertEqual(sorted(folders), [before, first, whole])


class TestMapAccess(IntegrationTestCase):
	"""`/m/…` and `?map=1` on the live server, with the Viewer's own ladder."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()
		cls.user = utils.make_user("mapdoor", "d2tmapdoor")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.docs = {}
		for slug, public in (("d2t-map-public", True), ("d2t-map-private", False)):
			doc = utils.make_prototype(cls.user, slug, files=TREE, is_public=public)
			cls.addClassCleanup(utils.drop_prototype, doc.name)
			cls.docs[slug] = maps.store(doc.name, recorded(), maps.revision(doc.name))

	def get(self, path: str, **kwargs):
		return utils.request("GET", path, **kwargs)

	def test_a_public_map_is_for_everyone(self):
		stamp = self.docs["d2t-map-public"]
		answer = self.get(f"/m/d2tmapdoor/d2t-map-public/{stamp}/map.json")
		picture = self.get(f"/m/d2tmapdoor/d2t-map-public/{stamp}/0-s.webp")

		self.assertEqual((answer.status_code, answer.json()["home"]), (200, "home"))
		self.assertEqual((picture.status_code, picture.content), (200, WEBP))
		self.assertEqual(picture.headers["content-type"], "image/webp")
		self.assertEqual(picture.headers["cache-control"], "public, max-age=600")
		self.assertEqual(self.get("/m/d2tmapdoor/d2t-map-public/state.json").json()["state"], "fresh")

	def test_a_bundle_of_stills_is_text_whoever_opens_it(self):
		stamp = self.docs["d2t-map-public"]
		path = f"/m/d2tmapdoor/d2t-map-public/{stamp}/0-c.br"
		answer = self.get(path, headers={"Accept-Encoding": "identity"}, stream=True)

		self.assertEqual((answer.status_code, answer.raw.read(decode_content=False)), (200, b"stills"))
		self.assertEqual(answer.headers["content-type"], "text/plain; charset=utf-8")
		self.assertEqual(answer.headers["content-encoding"], "br")
		self.assertEqual(answer.headers["x-content-type-options"], "nosniff")
		self.assertEqual(answer.headers["content-security-policy"], "sandbox; default-src 'none'")

	def test_a_private_map_is_not_there_for_anyone_else(self):
		stamp = self.docs["d2t-map-private"]
		stranger = utils.make_user("mapstranger", "d2tmapstranger")
		self.addCleanup(utils.drop_user, stranger)
		for path in (f"{stamp}/map.json", f"{stamp}/0-s.webp", f"{stamp}/0-c.br", "state.json"):
			theirs = self.get(
				f"/m/d2tmapdoor/d2t-map-private/{path}", headers=utils.api_auth_header(stranger), stream=True
			)
			self.assertEqual(theirs.status_code, 404, path)
			self.assertEqual(self.get(f"/m/d2tmapdoor/d2t-map-private/{path}").status_code, 404)
			mine = self.get(
				f"/m/d2tmapdoor/d2t-map-private/{path}", headers=utils.api_auth_header(self.user), stream=True
			)
			self.assertEqual(mine.status_code, 200)
			self.assertNotIn("public", mine.headers["cache-control"])

	def test_somebody_who_has_gone_is_not_on_a_map_that_named_them(self):
		editor = utils.make_user("mapgone", "d2tmapgone")
		self.addCleanup(utils.drop_user, editor)
		doc = utils.make_prototype(self.user, "d2t-map-people", files=TREE, is_public=True)
		self.addCleanup(utils.drop_prototype, doc.name)
		theirs = option("@d2tmapgone/slim", author="d2tmapgone", pic="var:row-a1b2:d2tmapgone-slim")
		adopted = option(
			"adopted/wide",
			author="d2tmapgone",
			pic="var:row-a1b2:adopted-wide",
			**{"from": "@d2tmapgone/slim"},
		)
		mine = option("card", **{"from": "@d2tmapgone/slim"})
		theirs_state = look("open", set="var:row-a1b2", of="@d2tmapgone/slim")
		answer = recorded(
			sets=[variants(options=[mine, theirs, adopted])],
			states=[look("empty"), theirs_state],
			problems=["src/variants/@d2tmapgone/slim.vue: broken", "src/Row.vue: no @vueuse/core"],
			screens=[screen("home", path="/home?v=row.@d2tmapgone/slim,kpi.card&s=data.empty")],
			flows=[
				{
					"id": "f",
					"name": "F",
					"source": "written",
					"main": 2,
					"steps": [step("Go", path="/home?v=row.@d2tmapgone/slim"), step("End")],
				}
			],
			pics={"home": [0, 1], theirs["pic"]: [0, 1], mine["pic"]: [0, 1]},
		)
		stamp = maps.store(doc.name, answer, maps.revision(doc.name))

		def shown() -> dict:
			frappe.db.commit()
			answer = self.get(f"/m/d2tmapdoor/d2t-map-people/{stamp}/map.json")
			self.assertEqual(answer.headers["cache-control"], "no-store")
			return answer.json()

		def options(recording: dict) -> list[tuple]:
			return [(o["value"], o["author"], o["from"]) for o in recording["sets"][0]["options"]]

		everything = shown()
		self.assertEqual(
			[value for value, *_ in options(everything)], ["card", "@d2tmapgone/slim", "adopted/wide"]
		)

		# Disabled: nothing of theirs, as on the page itself, until the account is enabled again.
		frappe.db.set_value("User", editor, "enabled", 0)
		now = shown()
		self.assertEqual(options(now), [("card", "", "")])
		self.assertEqual((len(now["states"]), now["problems"]), (1, ["src/Row.vue: no @vueuse/core"]))
		self.assertEqual(now["pics"].keys(), {"home", mine["pic"]})
		self.assertNotIn("d2tmapgone", json.dumps(now))
		self.assertEqual(now["screens"][0]["path"], "/home?v=,kpi.card&s=data.empty")
		self.assertEqual(len(now["flows"][0]["steps"]), 2)
		frappe.db.set_value("User", editor, "enabled", 1)
		self.assertEqual(shown(), everything)

		# Deleted: what the owner adopted is the owner's to keep. A later account with the name is somebody else.
		utils.drop_user(editor)
		for _ in range(2):
			now = shown()
			self.assertEqual(options(now), [("card", "", ""), ("adopted/wide", sharing.DELETED_AUTHOR, "")])
			self.assertNotIn("d2tmapgone", json.dumps(now))
			utils.make_user("mapgone", "d2tmapgone")

	def recorded_twice(self, slug: str):
		"""A private Prototype with a map of before and one of now, and what each answers a person."""
		doc = utils.make_prototype(self.user, slug, files=TREE)
		self.addCleanup(utils.drop_prototype, doc.name)
		self.addCleanup(frappe.cache().delete_value, maps._opened_up_key(doc.name))
		self.addCleanup(frappe.cache().delete_value, maps._again_key(doc.name))
		old, now = (maps.store(doc.name, recorded(), maps.revision(doc.name)) for _ in range(2))
		frappe.db.commit()

		def answers(user: str) -> list[int]:
			return [
				self.get(
					f"/m/d2tmapdoor/{slug}/{stamp}/map.json", headers=utils.api_auth_header(user)
				).status_code
				for stamp in (old, now)
			]

		self.assertEqual(answers(self.user), [200, 200])
		return doc, answers

	def test_no_map_of_before_is_there_once_it_is_public(self):
		doc, answers = self.recorded_twice("d2t-map-opens")
		stranger = utils.make_user("mapnewcomer", "d2tmapnewcomer")
		self.addCleanup(utils.drop_user, stranger)
		self.assertEqual(answers(stranger), [404, 404])
		access.set_level(doc, access.PUBLIC)
		frappe.db.commit()
		self.assertEqual((answers(self.user), answers(stranger)), ([404, 200], [404, 200]))

		access.set_level(doc, access.INVITED)
		frappe.db.commit()
		self.assertEqual((answers(self.user), answers(stranger)), ([404, 200], [404, 404]))

	def test_every_step_that_lets_somebody_new_in_leaves_only_the_map_of_now(self):
		organisation.confirm(self.user, self.user, organisation.CODE)
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"user": self.user})
		doc, _ = self.recorded_twice("d2t-map-steps")
		opens = {
			access.INVITED: {access.DOMAIN, access.LINK, access.PUBLIC},
			access.DOMAIN: {access.LINK, access.PUBLIC},
			access.LINK: {access.DOMAIN, access.PUBLIC},
			access.PUBLIC: set(),
		}
		for before, wider in opens.items():
			for after in access.LEVELS:
				with (
					self.subTest(before=before, after=after),
					patch.object(maps, "more_may_look") as told,
				):
					access.set_level(doc, before)
					told.reset_mock()
					access.set_level(doc, after)
					self.assertEqual(told.called, after in wider)

	def test_no_map_of_before_is_there_for_a_new_editor(self):
		doc, answers = self.recorded_twice("d2t-map-invites")
		editor = utils.make_user("mapeditor", "d2tmapeditor")
		self.addCleanup(utils.drop_user, editor)
		frappe.get_doc({"doctype": "Sketch Prototype Editor", "prototype": doc.name, "user": editor}).insert(
			ignore_permissions=True
		)
		frappe.db.commit()
		self.assertEqual((answers(self.user), answers(editor)), ([404, 200], [404, 200]))

	def test_no_map_of_before_is_there_for_an_invited_address(self):
		doc, answers = self.recorded_twice("d2t-map-address")
		guest = utils.make_user("mapaddress", "d2tmapaddress")
		self.addCleanup(utils.drop_user, guest)
		organisation.confirm(guest, guest, organisation.CODE)
		with set_user(self.user):
			email_invites.invite(doc, guest)
		frappe.db.commit()
		self.assertEqual((answers(self.user), answers(guest)), ([404, 200], [404, 200]))

		# They open it: the invite becomes their seat, and what they could see already stays.
		opened = self.get("/u/d2tmapdoor/d2t-map-address?map=1", headers=utils.api_auth_header(guest))
		self.assertEqual(utils.shell_slot(opened.text)["role"], "editor")
		frappe.db.commit()
		self.assertTrue(frappe.db.exists("Sketch Prototype Editor", {"prototype": doc.name, "user": guest}))
		self.assertEqual(answers(guest), [404, 200])

	def test_a_link_with_its_secret_opens_the_map_and_no_other_does(self):
		doc, _ = self.recorded_twice("d2t-map-link")
		access.set_level(doc, access.LINK)
		frappe.db.commit()
		page, files = "/u/d2tmapdoor/d2t-map-link", "/m/d2tmapdoor/d2t-map-link/state.json"
		self.assertEqual([self.get(f"{page}?map=1").status_code, self.get(files).status_code], [404, 404])

		opened = self.get(f"{page}?map=1&key={doc.link_key}")
		boot = utils.shell_slot(opened.text)
		self.assertEqual((boot["address"], boot["role"]), (f"{page}?key={doc.link_key}", "guest"))
		self.assertEqual(self.get(files, cookies=opened.cookies).status_code, 200)

		access.set_level(doc, access.INVITED)
		frappe.db.commit()
		self.assertEqual(self.get(files, cookies=opened.cookies).status_code, 404)

	def test_a_page_has_no_map(self):
		doc = utils.make_prototype(self.user, "d2t-map-page", files=TREE, is_public=True)
		self.addCleanup(utils.drop_prototype, doc.name)
		frappe.db.set_value("Sketch Prototype", doc.name, "is_page", 1)
		frappe.db.commit()
		answer = self.get("/u/d2tmapdoor/d2t-map-page?map=1")
		self.assertTrue(utils.shell_slot(answer.text)["is_page"], "the Page itself opens")
		self.assertEqual(self.get("/m/d2tmapdoor/d2t-map-page/state.json").status_code, 404)

	def test_the_sidecar_and_odd_names_are_not_there(self):
		stamp = self.docs["d2t-map-public"]
		for path in (
			"meta.json",
			f"{stamp}/meta.json",
			f"{stamp}/9-s.webp",
			"x/map.json",
			f"{stamp}/..%2Fmeta.json",
		):
			self.assertEqual(self.get(f"/m/d2tmapdoor/d2t-map-public/{path}").status_code, 404)

	def test_the_map_page_carries_no_source_and_is_not_framed(self):
		answer = self.get("/u/d2tmapdoor/d2t-map-public?map=1")

		self.assertEqual(answer.status_code, 200)
		self.assertNotIn(TREE["src/App.vue"].strip(), answer.text)
		self.assertIn("frame-ancestors 'none'", answer.headers["content-security-policy"])
		boot = utils.shell_slot(answer.text)
		self.assertEqual(
			(boot["role"], boot["base"], boot["map"]["state"]),
			("guest", "/m/d2tmapdoor/d2t-map-public/", "fresh"),
		)
		self.assertEqual(boot["csrf_token"], "")
		self.assertEqual(self.get("/u/d2tmapdoor/d2t-map-private?map=1").status_code, 404)

	def test_the_map_page_knows_who_may_comment_and_note(self):
		guest = utils.shell_slot(self.get("/u/d2tmapdoor/d2t-map-public?map=1").text)
		self.assertEqual(
			(guest["me"], guest["sign_in"], guest["comments_open"], guest["badges"], guest["annotations"]),
			(None, True, 0, None, None),
		)

		owner = utils.shell_slot(
			self.get("/u/d2tmapdoor/d2t-map-public?map=1", headers=utils.api_auth_header(self.user)).text
		)
		self.assertEqual(
			(owner["role"], owner["me"]["username"], owner["sign_in"]), ("owner", "d2tmapdoor", False)
		)
		self.assertIsInstance(owner["annotations"], dict)
		self.assertIsInstance(owner["annotations_epoch"], int)
		self.assertNotIn("rev", owner, "the canvas never reloads as the agent writes")


LIVE = {
	"src/App.vue": "<script setup lang='ts'>\nimport { RouterView } from 'vue-router'\n</script>\n<template><RouterView /></template>\n",
	"src/router.ts": (
		"import Home from './pages/Home.vue'\nimport Request from './pages/Request.vue'\n"
		"export default [{ path: '/', component: Home }, { path: '/requests/:id', component: Request }]\n"
	),
	"src/pages/Home.vue": (
		"<template><main class='p-5'><h1>Requests</h1>"
		"<router-link to='/requests/7'>Leave for Asha</router-link></main></template>\n"
	),
	"src/pages/Request.vue": (
		"<script setup lang='ts'>\nimport { Button, toast } from 'frappe-ui'\nimport { useRouter } from 'vue-router'\n"
		"const router = useRouter()\nfunction answer(word: string) { toast.success(`Leave ${word}`); router.push('/') }\n</script>\n"
		"<template><main class='p-5'><h1>Leave request</h1>"
		"<Button @click=\"answer('rejected')\">Reject</Button> "
		"<Button variant='solid' @click=\"answer('approved')\">Approve</Button></main></template>\n"
	),
}

DARK_PAGE = {
	"src/App.vue": (
		"<script setup lang='ts'>\nimport { RouterView } from 'vue-router'\n</script>\n"
		"<template><RouterView v-slot='{ Component }'><Transition appear mode='out-in' enter-from-class='opacity-0' "
		"enter-active-class='transition-opacity duration-200'><component :is='Component' /></Transition></RouterView></template>\n"
	),
	"src/router.ts": "import Home from './pages/Home.vue'\nexport default [{ path: '/', component: Home }]\n",
	"src/pages/Home.vue": "<template><main class='h-screen bg-surface-gray-10'>Dark</main></template>\n",
}

FLOW = """export default {
  name: 'Answer a leave request',
  start: '/',
  steps: [
    { name: 'Opens the requests' },
    { name: 'Reads the request', do: { click: 'Leave for Asha' } },
    {
      choice: 'Approve the leave?',
      ways: [
        { label: 'Approve', steps: [{ name: 'Leave approved', do: { click: 'Approve' } }] },
        { label: 'Reject', steps: [{ name: 'Leave rejected', do: { click: 'Reject' } }] },
      ],
    },
  ],
}
"""


SCROLLED = {
	"src/App.vue": "<template><RouterView /></template>\n",
	"src/router.ts": "import Home from './pages/Home.vue'\nexport default [{ path: '/', component: Home }]\n",
	"src/pages/Home.vue": (
		"<script setup lang='ts'>\nimport { ref } from 'vue'\nconst open = ref(false)\n</script>\n"
		"<template><main style='height:3000px;background:#fff'>"
		"<i style='position:absolute;left:0;top:100px;width:100px;height:100px;background:#000' />"
		"<header style='position:fixed;inset:0 0 auto 0;height:60px;background:#000' />"
		"<button style='position:absolute;top:1500px' @click='open = true'>Ask</button>"
		"<div v-if='open' role='dialog' style='position:fixed;left:440px;top:250px;width:400px;height:300px;background:#000'>Sure?</div>"
		"</main></template>\n"
	),
	"src/flows/ask.ts": "export default { name: 'Ask', start: '/', steps: [{ name: 'Opens' }, { name: 'Is asked', do: { click: 'Ask' } }, "
	+ "".join(f"{{ name: 'Down {y}', do: {{ scroll: {y} }} }}, " for y in range(300, 800, 100))
	+ "{ name: 'Back up', do: { scroll: 0 } }] }\n",
}

# A form that says what is missing only when it is sent, with a select and a date that frappe-ui marks as required.
ASKING = {
	**SCROLLED,
	"src/router.ts": (
		"import Home from './pages/Home.vue'\nimport Sent from './pages/Sent.vue'\n"
		"export default [{ path: '/', component: Home }, { path: '/sent', component: Sent }]\n"
	),
	"src/pages/Sent.vue": "<template><h1>Sent</h1></template>\n",
	"src/pages/Home.vue": (
		"<script setup lang='ts'>\nimport { ref } from 'vue'\nimport { useRouter } from 'vue-router'\nimport { Button, FormControl } from 'frappe-ui'\n"
		"const router = useRouter()\nconst form = ref({ name: '', team: '', join: '' })\nconst said = ref(false)\n"
		"const wrong = (key: string) => (said.value && !form.value[key] ? `Pick a ${key}` : '')\n"
		"function send() {\n  said.value = true\n  if (Object.values(form.value).every(Boolean)) router.push('/sent')\n}\n</script>\n"
		"<template><h1>Invite</h1>"
		"<FormControl v-model='form.name' label='Name' required :error=\"wrong('name')\" />"
		"<FormControl v-model='form.team' type='select' label='Team' required :options=\"['Design', 'Sales']\" placeholder='Pick a team' :error=\"wrong('team')\" />"
		"<FormControl v-model='form.join' type='date' label='Join date' required :error=\"wrong('join')\" />"
		"<Button variant='solid' label='Send invite' @click='send' /></template>\n"
	),
}
del ASKING["src/flows/ask.ts"]

ODD = """export default [
  { name: 'Number', start: '/', steps: [{ name: 'Opens' }, { name: 'Types', do: { type: 500, into: 'Amount' } }] },
  { name: 'Words', start: '/', steps: [{ name: 'Opens' }, { name: 'Presses', do: '=Approve' }] },
  { name: 'Selector', start: '/', steps: [{ name: 'Opens' }, { name: 'Presses', do: { click: 'css:[[[' } }] },
  { name: 'Back', start: '/', steps: [{ name: 'Opens' }, { choice: 'Which?', ways: [{ label: 'A', back: 'Opens' }, { label: 'B', back: 'Opens' }] }] },
  { name: 'Twice', start: '/', steps: [{ name: 'Opens' }, { choice: 'One?', ways: [{ label: 'A' }, { label: 'B', back: 'Opens' }] }, { choice: 'Two?', ways: [{ label: 'A' }, { label: 'B', back: 'Opens' }] }] },
]
"""


def variants_of(name: str, *slots: tuple[str, str], default: str = "") -> str:
	filled = "".join(f"<template #{slot}>{body}</template>" for slot, body in slots)
	return f"<Variants name='{name}'{f' default={chr(39)}{default}{chr(39)}' if default else ''}>{filled}</Variants>"


def bar(color: str, width: int = 200) -> str:
	return f"<div style='width:{width}px;height:100px;background:{color}'></div>"


USES = "import { ref } from 'vue'\nimport { Dialog } from 'frappe-ui'\nimport { Variants, useDemoState } from 'sketch:variants'\n"

# A set in every place one can be: on the page, in an option of another, in a closed dialog, behind a button, for one role
# only, as a whole page, and in a file no page uses.
PLACES = {
	"src/App.vue": f"<script setup lang='ts'>\n{USES}const role = useDemoState('Role', ['Employee', 'Manager'])\n</script>\n"
	f"<template><RouterView />{variants_of('Team', ('one', '<p>One</p>'), ('two', '<p>Two</p>')).replace('<Variants', '<Variants v-if="role === `Manager`"')}</template>\n",
	"src/router.ts": (
		"import Home from './pages/Home.vue'\nimport Whole from './pages/Whole.vue'\n"
		"export default [{ path: '/', component: Home }, { path: '/whole', component: Whole }]\n"
	),
	"src/components/Row.vue": f"<script setup lang='ts'>\n{USES}const load = useDemoState('Load', ['Ready', 'Busy'], {{ of: 'Row/Card' }})\n</script>\n"
	f"<template>{variants_of('Row', ('card', '<b v-if="load === `Busy`">Busy</b>' + bar('#000')), ('line', '<Inner />'))}</template>\n".replace(
		"const load", "import Inner from './Inner.vue'\nconst load"
	),
	"src/components/Inner.vue": f"<script setup lang='ts'>\n{USES}</script>\n<template>{variants_of('Inner', ('dark', bar('#000', 300)), ('light', bar('#fff', 300)))}</template>\n",
	"src/components/Lost.vue": f"<script setup lang='ts'>\n{USES}</script>\n<template>{variants_of('Lost', ('a', 'A'), ('b', 'B'))}</template>\n",
	"src/pages/Home.vue": f"<script setup lang='ts'>\n{USES}import Row from '../components/Row.vue'\nconst data = useDemoState('Data', ['Filled', 'Empty', 'Full'])\nconst ask = ref(false)\nconst more = ref(false)\n</script>\n"
	"<template><main style='padding:40px;background:#fff'><Row /><div style='height:200px;background:#000'></div><p>{{ data === 'Empty' ? 'Nothing' : 'Asha' }}</p><router-link to='/whole'>Whole</router-link>"
	f"<button @click='more = !more'>More</button><div v-if='more'>{variants_of('Panel', ('top', '<p>Top</p>'), ('side', '<p>Side</p>'), default='side')}</div>"
	f"<Dialog v-model:open='ask' title='Ask'>{variants_of('Form', ('short', '<p>Short</p>'), ('long', '<p>Long</p>'))}</Dialog></main></template>\n",
	"src/pages/Whole.vue": f"<script setup lang='ts'>\n{USES}</script>\n<template>{variants_of('Whole', ('plain', '<h1>Plain</h1>'), ('dark', '<div style=`height:800px;background:#000`></div>'.replace('`', chr(34))))}</template>\n",
	"src/variants/@d2tmaplive/wide.vue": "<variant set='Row' name='Wide' />\n<template><div style='width:400px;height:100px;background:#000'></div></template>\n",
}

# Sets with nothing to see before something is pressed: in a sheet under the edge of the window, two presses away, and a
# button whose options are the menus it opens. The page hears of its state only when that changes.
PRESSED = {
	"src/App.vue": "<template><RouterView /></template>\n",
	"src/router.ts": "import Home from './pages/Home.vue'\nexport default [{ path: '/', component: Home }]\n",
	"src/components/Menu.vue": "<script setup lang='ts'>\nimport { ref } from 'vue'\nconst open = ref(false)\ndefineProps<{ item: string }>()\n</script>\n"
	"<template><button @click='open = !open'>Options</button><div v-if='open' role='menu' style='position:fixed;left:300px;top:100px;width:200px;height:100px'>{{ item }}</div></template>\n",
	"src/pages/Home.vue": f"<script setup lang='ts'>\n{USES}import {{ watch }} from 'vue'\nimport Menu from '../components/Menu.vue'\n"
	"const up = ref(false)\nconst tab = ref('all')\nconst phase = ref('Start')\nwatch(useDemoState('Phase', ['Start', 'Done']), (value) => (phase.value = value))\n</script>\n"
	f"<template><main style='padding:40px'><h1>{{{{ phase }}}}</h1>{variants_of('Actions', ('few', '<Menu item="Edit" />'), ('many', '<Menu item="Delete" />'))}"
	"<button @click='up = true'>Details</button>"
	f"<section :style=\"{{ position: 'fixed', left: 0, top: up ? '400px' : '900px', width: '600px', height: '300px' }}\">{variants_of('Sheet', ('rows', '<p>Rows</p>'), ('cards', '<p>Cards</p>'))}"
	f"<div v-if='up'><button role='tab' @click='tab = &quot;notes&quot;'>Notes</button><div v-if='tab === &quot;notes&quot;'>{variants_of('Notes', ('list', '<p>List</p>'), ('wall', '<p>Wall</p>'))}</div></div></section></main></template>\n",
}

EDGE = "border:1px solid rgb(0, 0, 0)"
#: In dark the page is another colour, `--fades` is that of the page, and `--faint` is an edge that is not there.
THEMED = (
	"<style>:root{--page:#eee;--fades:#fff;--faint:#000}"
	"[data-theme=dark]{--page:#123;--fades:#123;--faint:transparent}</style>"
)
PHOTO = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 8 8'%3E{}%3C/svg%3E"
WHOLE, HOLED = (
	PHOTO.format(shape)
	for shape in (
		"%3Crect width='8' height='8' fill='red'/%3E",
		"%3Ccircle cx='4' cy='4' r='2' fill='red'/%3E",
	)
)


def block(css: str = "", inside: str = "", width: int = 200, height: int = 100) -> str:
	return f'<div style="box-sizing:border-box;width:{width}px;height:{height}px;{css}">{inside}</div>'


#: What draws its own card, by a background with an edge to it. The first two were cards before any other was.
CARDS = {
	"edged": block(f"background:rgb(0, 0, 0);border-radius:16px;{EDGE}"),
	"raised": block("background:#fff;border-radius:999px 999px 0 0;box-shadow:0 4px 12px #0006", width=300),
	"cut": block(f"background:#fff;{EDGE}", width=3000),
}
#: By an edge all round it alone, or by a fill of its own.
RINGED = {
	"bare": block(f"border-radius:16px;{EDGE}"),
	"dashed": block("border:2px dashed #888"),
	"outline": block("border-radius:8px;outline:1px solid #888"),
	"ring": block("box-shadow:0 0 #0000, 0 0 0 1px #0003"),
	"wrapped": block("", block(f"border-radius:12px;{EDGE}")),
}
FILLED = {
	"flat": block("background:#fff;border-radius:16px"),
	"tint": block("background:rgba(0, 0, 0, 0.5)"),
	"gradient": block("background:linear-gradient(90deg, #0000, #60c)"),
	"image": block(f"background:url(&quot;{WHOLE.replace(chr(39), '%27')}&quot;) 0 0 / cover"),
	"photo": block(
		"overflow:hidden;border-radius:9px", f'<img src="{WHOLE}" style="width:100%;height:100%">'
	),
	"tall": block("overflow:hidden;border-radius:9px", f'<img src="{WHOLE}" alt="" style="width:100%">'),
}
#: What needs a box round it, since nothing of its own says where it ends.
PLAIN = {
	"words": block(),
	"divider": block("border-bottom:1px solid #000"),
	"sides": block("border:1px solid #000;border-width:1px 0"),
	"unseen": block("border:1px solid transparent"),
	"same": block("border:1px solid #eee"),
	"as_page": block("background:#eee"),
	"inner": block("padding:12px", block(EDGE, width=176, height=76)),
	"two": block(f"background:#fff;{EDGE}") + "<p>And a line</p>",
	"soft": block("box-shadow:0 2px 8px #0006"),
	"holed": block("", f'<img src="{HOLED}" style="width:100%;height:100%">'),
	"cut_edge": block("overflow:hidden", block(f"margin:-2px;{EDGE}", width=204, height=104)),
	# The canvas has this colour, so nobody would see where it ends there.
	"as_canvas": block("background:#f8f8f8"),
	# Of one theme alone.
	"fades": block("background:var(--fades)"),
	"faint": block("border:1px solid var(--faint)"),
}


def cards_on(css: str, **sets: dict) -> dict:
	"""A page of sets, each on a background of its own."""
	shown = "".join(
		f'<section style="padding:40px;{css}">{variants_of(name, *options.items())}</section>'
		for name, options in sets.items()
	)
	return {
		"src/App.vue": "<template><RouterView /></template>\n",
		"src/router.ts": "import Home from './pages/Home.vue'\nexport default [{ path: '/', component: Home }]\n",
		"src/pages/Home.vue": f"<script setup lang='ts'>\n{USES}</script>\n<template><main>{shown}</main></template>\n{THEMED}\n",
	}


class TestMapRecording(MapCase):
	"""Real recordings, in checkd's browser."""

	suffix = "maplive"

	def setUp(self):
		utils.require_webserver()
		utils.require_checkd()
		utils.require_runtime()
		super().setUp()

	def recorded(self, files: dict) -> dict:
		prototype_files.write_files(
			self.doc.name, [{"path": path, "content": content} for path, content in files.items()]
		)
		frappe.db.commit()
		with patch.object(map_views, "queue"):
			stamp = maps.record(self.doc.name)
		self.assertTrue(stamp, maps.meta(self.doc.name))
		with open(maps.file_path(self.doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			return json.load(handle)

	def viewed(self, files: dict) -> tuple[dict, dict, dict]:
		"""The whole map, its options by `<set>/<option>` and its states by `<screen or set>/<state>`."""
		self.assertTrue(self.recorded(files)["pending"])
		stamp = map_views.record(self.doc.name)
		self.assertTrue(stamp)
		with open(maps.file_path(self.doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			found = json.load(handle)
		options = {
			f"{one['name']}/{o['label']}": {**o, "in": one} for one in found["sets"] for o in one["options"]
		}
		return found, options, {f"{s.get('set', s['screen'])}/{s['option']}": s for s in found["states"]}

	def shade(self, picture: str, at: tuple[int, int]) -> int:
		"""How light a stored picture is at a place on it, on white, 0 to 255."""
		with Image.open(
			maps.file_path(self.doc.name, maps.meta(self.doc.name)["stamp"], f"{picture}.webp")
		) as opened:
			whole = opened.convert("RGBA")
			return (
				Image.alpha_composite(Image.new("RGBA", whole.size, "white"), whole).convert("L").getpixel(at)
			)

	def test_the_screens_the_links_and_both_ways_of_a_decision_are_found(self):
		found = self.recorded(LIVE)

		self.assertEqual([s["name"] for s in found["screens"]], ["Home", "Request"])
		self.assertIn([found["screens"][0]["id"], found["screens"][1]["id"]], found["links"])
		(flow,) = [f for f in found["flows"] if f["forks"]]
		ways = {flow["forks"][0]["first"], *(p["label"] for p in flow["forks"][0]["paths"])}
		self.assertEqual(ways, {"Approve", "Reject"})
		self.assertTrue(all(s["id"] in found["pics"] for s in found["screens"]))
		on = self.elements(found, found["screens"][1]["id"])
		self.assertEqual([row[6] for row in on if row[5] == "button"], ["Reject", "Approve"])

	def elements(self, found: dict, key: str) -> list:
		return lists_of(self.doc.name, maps.meta(self.doc.name)["stamp"])[str(found["pics"][key][0])]

	def test_a_written_flow_is_shown_as_it_is_written(self):
		found = self.recorded({**LIVE, "src/flows/answer.ts": FLOW})

		(flow,) = found["flows"]
		self.assertEqual(
			(flow["name"], flow["source"], flow["main"]), ("Answer a leave request", "written", 3)
		)
		self.assertEqual([s["name"] for s in flow["steps"]][2:], ["Leave approved", "Leave rejected"])
		self.assertEqual(flow["forks"][0]["question"], "Approve the leave?")
		self.assertTrue(all("at" in s for s in flow["steps"][1:]))
		self.assertEqual(found["problems"], [])

	def test_a_file_of_nonsense_costs_its_own_steps_and_not_the_map(self):
		found = self.recorded(
			{
				**LIVE,
				"src/flows/answer.ts": FLOW,
				"src/flows/odd.ts": ODD,
				"src/flows/none.ts": "export default [null, 7, { name: 1, steps: [null] }]",
			}
		)

		self.assertEqual(len(found["screens"]), 2)
		flows = {flow["id"]: flow for flow in found["flows"]}
		self.assertFalse(any(s["problem"] for s in flows["answer"]["steps"]))
		said = "\n".join(found["problems"])
		for words in (
			"type takes text",
			"do takes go, click",
			"[[[",
			"the first, which carries on",
			"right after another one",
		):
			self.assertIn(words, said)

	def test_a_picture_has_the_styles_of_the_page_and_is_taken_after_its_transition(self):
		found = self.recorded(DARK_PAGE)

		number = found["pics"][found["home"]][0]
		with Image.open(
			maps.file_path(self.doc.name, maps.state(self.doc.name)["stamp"], f"{number}-s.webp")
		) as picture:
			# The Runtime's own stylesheet makes this page dark. It is out of a sandboxed page's reach, and the
			# page is white until the transition is over.
			self.assertLess(picture.convert("L").getpixel((320, 200)), 60)

	def test_a_dialog_and_a_header_stay_in_place_on_a_scrolled_page(self):
		found = self.recorded(SCROLLED)

		(flow,) = found["flows"]
		self.assertEqual(flow["steps"][1]["problem"], "")
		dark = []
		for number in (1, len(flow["steps"]) - 1):
			picture = f"{found['pics'][f'flow:{flow["id"]}:{number}'][0]}-s.webp"
			with Image.open(
				maps.file_path(self.doc.name, maps.state(self.doc.name)["stamp"], picture)
			) as opened:
				grey = opened.convert("L")
				dark.append([grey.getpixel(at) < 60 for at in ((20, 10), (320, 200), (20, 75), (20, 200))])
		# The dialog is on the picture where it is, and the button far below is on none.
		on = self.elements(found, f"flow:{flow['id']}:1")
		self.assertIn([440, 250, 400, 300, "div", "Sure?"], [row[1:7] for row in on])
		self.assertNotIn("button", [row[5] for row in self.elements(found, found["home"])])
		# The bar at the top and the dialog in the middle are there on both, and the mark on the page only when it is
		# back at its top. The rest is white.
		self.assertEqual(dark, [[True, True, False, False], [True, True, True, False]])

	def test_a_found_flow_fills_the_select_and_the_date_a_form_asks_for(self):
		(flow,) = self.recorded(ASKING)["flows"]

		self.assertEqual([step["label"] for step in flow["steps"]], ["", "Fill in", "Send invite"])
		self.assertEqual(flow["steps"][-1]["screen"], "sent")

	def test_a_screen_no_link_opens_shows_a_real_record(self):
		people = "export const people = [{ id: 'asha', name: 'Asha Rao', note: 'Joined in March, sits in Pune, looks after payroll for the west.' }]\n"
		person = (
			"<script setup lang='ts'>\nimport { useRoute } from 'vue-router'\nimport { people } from '../data'\n"
			"const one = people.find((p) => p.id === useRoute().params.id)\n</script>\n"
			"<template><h1>Person</h1><p v-if='one'>{{ one.name }}: {{ one.note }}</p><p v-else>Person not found</p></template>\n"
		)
		router = (
			"import Home from './pages/Home.vue'\nimport Person from './pages/Person.vue'\n"
			"export default [{ path: '/', component: Home }, { path: '/people/:id', component: Person }]\n"
		)
		files = {
			**SCROLLED,
			"src/data.ts": people,
			"src/router.ts": router,
			"src/pages/Home.vue": "<template><h1>Home</h1></template>\n",
			"src/pages/Person.vue": person,
		}
		del files["src/flows/ask.ts"]

		(shown,) = [s for s in self.recorded(files)["screens"] if s["route"] == "/people/:id"]

		self.assertEqual((shown["path"], bool(shown.get("problem"))), ("/people/asha", False))

	def test_a_found_flow_sends_a_form_with_the_button_that_sends_it(self):
		"""Not with the row button that adds one more line, nor with another way to do it all."""
		page = ASKING["src/pages/Home.vue"].replace(
			"<Button variant='solid' label='Send invite' @click='send' />",
			"<Button label='Send invite' @click='send' /><Button label='Continue with Google' /><Button label='Add row' />",
		)
		start = "<template><Button variant='solid' label='New invite' @click='open = true' /><div v-if='open' role='dialog'>"
		page = (
			page.replace("<template>", start, 1)
			.replace("</template>", "</div></template>")
			.replace("const said =", "const open = ref(false)\nconst said =")
		)

		(flow,) = [
			f
			for f in self.recorded({**ASKING, "src/pages/Home.vue": page})["flows"]
			if f["steps"][1]["label"] == "New invite"
		]

		self.assertEqual(
			[step["label"] for step in flow["steps"]], ["", "New invite", "Fill in", "Send invite"]
		)

	def test_a_form_of_several_pages_is_followed_to_its_end(self):
		"""Every page has the same button, at one address."""
		page = (
			"<script setup lang='ts'>\nimport { ref } from 'vue'\nimport { useRouter } from 'vue-router'\nimport { Button, FormControl } from 'frappe-ui'\n"
			"const router = useRouter()\nconst at = ref(0)\nconst given = ref(['', '', 'Free'])\nconst titles = ['Basics', 'Venue', 'Tickets']\n"
			"function next() {\n  if (!given.value[at.value]) return\n  if (at.value === 2) router.push('/sent')\n  else at.value++\n}\n</script>\n"
			"<template><h1>{{ titles[at] }}</h1><FormControl :key='at' v-model='given[at]' :label='titles[at]' required />"
			"<Button variant='solid' :label=\"at === 2 ? 'Create event' : 'Continue'\" @click='next' /></template>\n"
		)
		router = ASKING["src/router.ts"].replace(
			"export default [",
			"import Form from './pages/Form.vue'\nexport default [{ path: '/new', component: Form }, ",
		)
		home = "<template><h1>Events</h1><router-link to='/new'>New event</router-link></template>\n"

		flows = self.recorded(
			{**ASKING, "src/router.ts": router, "src/pages/Home.vue": home, "src/pages/Form.vue": page}
		)["flows"]

		(flow,) = [f for f in flows if f["steps"][0]["screen"] == "home"]
		self.assertEqual(
			[step["label"] for step in flow["steps"]],
			["", "New event", "Fill in", "Continue", "Fill in", "Continue", "Create event"],
		)
		self.assertEqual(flow["steps"][3]["name"], "Venue")
		self.assertEqual(flow["steps"][-1]["screen"], "sent")

	def test_every_page_with_a_picture_is_kept_itself(self):
		found = self.recorded(SCROLLED)

		self.assertEqual(found["copies"].keys(), found["pics"].keys())
		stamp = maps.meta(self.doc.name)["stamp"]
		for bundle, _place in found["copies"].values():
			self.assertTrue(os.path.isfile(maps.file_path(self.doc.name, stamp, f"{bundle}-c.br")))

	def test_every_option_has_a_picture_wherever_its_set_is(self):
		found, options, _states = self.viewed(PLACES)

		self.assertEqual(len(options), 15, list(options))
		missing = {name: o["why"] for name, o in options.items() if o["pic"] not in found["pics"]}
		self.assertEqual(
			missing,
			{"Lost/A": "No page of the prototype uses it.", "Lost/B": "No page of the prototype uses it."},
		)
		self.assertEqual({name for name, o in options.items() if o.get("reason") == "no-page"}, set(missing))
		under = {o["in"]["name"]: (o["in"]["screen"], o["in"]["under"]) for o in options.values()}
		self.assertEqual(
			under,
			{
				"Row": ("home", ""),
				"Inner": ("home", "In Line"),
				"Panel": ("home", "After More"),
				"Form": ("home", "In Ask"),
				"Team": ("home", "Seen as Manager"),
				"Whole": ("whole", ""),
				"Lost": ("", ""),
			},
		)
		self.assertTrue(options["Panel/Side"]["isDefault"])
		self.assertEqual(options["Row/Line"]["path"], "/?v=row.line")
		self.assertEqual(
			(options["Row/Wide"]["author"], options["Row/Wide"]["value"]), ("d2tmaplive", "@d2tmaplive/wide")
		)

		# Each alone, with the 64 pixels a card has around it at two to one, on a picture as large as the largest.
		self.assertEqual(options["Row/Card"]["in"]["part"], [40, 40, 400, 100])
		self.assertEqual(options["Row/Card"]["part"][:2], [40, 40])
		self.assertLess(options["Row/Card"]["part"][2], 400)
		self.assertEqual(options["Row/Wide"]["part"], [40, 40, 400, 100])
		card, wide = (f"{found['parts'][options[name]['pic']][0]}-p" for name in ("Row/Card", "Row/Wide"))
		self.assertLess(self.shade(card, (300, 150)), 60)
		self.assertGreater(self.shade(card, (700, 150)), 200)
		self.assertLess(self.shade(wide, (700, 150)), 60)
		self.assertGreater(self.shade(wide, (20, 150)), 200)
		# Not with the black bar that is right under it on the page.
		self.assertGreater(self.shade(wide, (300, 400)), 200)

		self.assertIsNone(options["Whole/Dark"]["in"]["part"])
		self.assertNotIn(options["Whole/Dark"]["pic"], found["parts"])
		self.assertLess(self.shade(f"{found['pics'][options['Whole/Dark']['pic']][0]}-s", (320, 200)), 60)

	def test_options_with_nothing_to_draw_still_say_why(self):
		lost = "src/components/Lost.vue"
		home = {"src/pages/Home.vue": "<template><p>Hi</p></template>\n"}
		_found, options, _states = self.viewed({**cards_on("", Card=CARDS), **home, lost: PLACES[lost]})

		self.assertEqual({o["reason"] for o in options.values()}, {"no-page"})
		self.assertEqual(set(options), {"Lost/A", "Lost/B"})

	def cards(self, options: dict) -> dict:
		return {name: o["card"] for name, o in options.items() if "card" in o}

	def parts(self, found: dict, option: dict) -> list:
		"""The picture of an option alone, in light and in dark."""
		stamp = maps.meta(self.doc.name)["stamp"]
		return [
			Image.open(maps.file_path(self.doc.name, stamp, f"{n}-p.webp")).convert("RGBA")
			for n in found["parts"][option["pic"]]
		]

	def test_a_card_is_known_by_its_own_background_and_edge_and_drawn_on_nothing(self):
		found, options, _states = self.viewed(cards_on("background:var(--page)", Card={**CARDS, **PLAIN}))

		self.assertEqual(
			self.cards(options), {"Card/Edged": [16, 16, 16, 16], "Card/Raised": [100, 100, 0, 0]}
		)
		clear, solid = (self.parts(found, options[name])[0] for name in ("Card/Edged", "Card/Words"))
		# 64 pixels around the card at two to one, and nothing in its corners.
		self.assertEqual([clear.getpixel(at)[3] for at in ((40, 40), (130, 130))], [0, 0])
		self.assertEqual(clear.getpixel((300, 200)), (0, 0, 0, 255))
		self.assertEqual(solid.getpixel((10, 10))[3], 255)

	def test_one_with_an_edge_all_round_or_a_fill_is_a_card_with_the_page_in_it(self):
		found, options, _states = self.viewed(
			cards_on("background:var(--page)", Edge={**RINGED, "words": block()}, Fill=FILLED)
		)

		rounded = {
			"Edge/Bare": 16,
			"Edge/Dashed": 0,
			"Edge/Outline": 8,
			"Edge/Ring": 0,
			"Edge/Wrapped": 12,
			"Fill/Flat": 16,
			"Fill/Tint": 0,
			"Fill/Gradient": 0,
			"Fill/Image": 0,
			"Fill/Photo": 9,
		}
		self.assertEqual(self.cards(options), {name: [r] * 4 for name, r in rounded.items()})
		# The page of each theme inside it, and nothing in the corners or round it.
		for name in ("Edge/Bare", "Edge/Dashed", "Edge/Outline", "Edge/Ring", "Edge/Wrapped"):
			for picture, page in zip(
				self.parts(found, options[name]), ((238, 238, 238), (17, 34, 51)), strict=True
			):
				self.assertEqual(picture.getpixel((40, 40))[3], 0, name)
				inside = picture.getpixel((328, 228))
				self.assertEqual(inside[3], 255, name)
				for is_, should in zip(inside, page, strict=False):
					self.assertAlmostEqual(is_, should, delta=2, msg=name)
		self.assertEqual(self.parts(found, options["Edge/Bare"])[0].getpixel((130, 130))[3], 0)
		light, dark = self.parts(found, options["Fill/Tint"])
		self.assertAlmostEqual(light.getpixel((328, 228))[0], 119, delta=2)
		self.assertAlmostEqual(dark.getpixel((328, 228))[2], 26, delta=2)

	def test_one_that_shows_a_picture_through_itself_is_no_card(self):
		found, options, _states = self.viewed(
			cards_on(
				"background:linear-gradient(red, blue)",
				Card={"bare": RINGED["bare"], "flat": FILLED["flat"], "edged": CARDS["edged"]},
			)
		)

		self.assertEqual(set(self.cards(options)), {"Card/Flat", "Card/Edged"})
		self.assertEqual(
			self.parts(found, options["Card/Flat"])[0].getpixel((328, 228)), (255, 255, 255, 255)
		)

	def test_a_role_is_listed_on_a_screen_only_when_more_than_the_bars_of_the_app_changes(self):
		use = f"<script setup lang='ts'>\n{USES}const role = useDemoState('Role', ['Employee', 'Manager'])\n</script>\n"
		app = "<template><div style='height:48px'>{{ role }}</div><nav v-if='role === `Manager`'>Team</nav><RouterView /></template>\n"
		pages = "import Home from './pages/Home.vue'\nimport Pay from './pages/Pay.vue'\nimport Rules from './pages/Rules.vue'\n"
		_found, _options, states = self.viewed(
			{
				"src/App.vue": use + app,
				"src/router.ts": f"{pages}export default [{{ path: '/', component: Home }}, {{ path: '/pay', component: Pay }}, {{ path: '/rules', component: Rules }}]\n",
				"src/pages/Home.vue": "<template><h1>Home</h1></template>\n",
				"src/pages/Pay.vue": use
				+ "<template><h1>Pay</h1><p v-if='role === `Manager`'>Approve</p></template>\n",
				"src/pages/Rules.vue": "<template><h1>Rules</h1></template>\n",
			}
		)

		self.assertEqual(set(states), {"home/Manager", "pay/Manager"})

	def test_a_set_that_shows_nothing_yet_is_drawn_after_what_opens_it(self):
		found, options, states = self.viewed(PRESSED)

		self.assertEqual({name for name, o in options.items() if o["pic"] not in found["pics"]}, set())
		self.assertEqual(
			{o["in"]["name"]: o["in"]["under"] for o in options.values()},
			{"Actions": "After Options", "Sheet": "After Details", "Notes": "After Notes"},
		)
		# The button with the menu it opened.
		x, y, wide, high = options["Actions/Few"]["in"]["part"]
		self.assertLess(x, 100)
		self.assertGreaterEqual((x + wide, y + high), (500, 200))
		self.assertIn(states["home/Done"]["pic"], found["pics"])

	def test_a_state_a_role_and_a_state_of_an_option_have_a_picture_where_they_differ(self):
		found, options, states = self.viewed(PLACES)

		self.assertEqual(
			{(s["name"], s["option"]) for s in states.values()},
			{("Data", "Empty"), ("Data", "Full"), ("Role", "Manager"), ("Load", "Busy")},
		)
		self.assertIn(states["home/Empty"]["pic"], found["pics"])
		self.assertNotIn(states["home/Full"]["pic"], found["pics"])
		self.assertEqual(
			(states["home/Full"]["why"], states["home/Full"]["reason"]),
			("Looks the same as the default", "same"),
		)
		self.assertEqual((states["home/Manager"]["kind"], states["home/Manager"]["app"]), ("role", True))
		self.assertIn(states["home/Manager"]["pic"], found["pics"])
		of = states[f"{options['Row/Card']['in']['id']}/Busy"]
		self.assertEqual((of["of"], of["pic"] in found["pics"]), ("card", True))

	def test_the_theme_a_prototype_starts_in_is_not_the_only_one_it_has(self):
		def app(script: str) -> dict:
			page = f"<script setup lang='ts'>\nconst root = document.documentElement\n{script}\n</script>\n<template><RouterView /></template>\n"
			return {**LIVE, "src/App.vue": page}

		starts = "root.setAttribute('data-theme', 'light')"
		holds = "new MutationObserver(() => { if (root.dataset.theme !== 'light') root.dataset.theme = 'light' }).observe(root, { attributes: true })"
		self.assertEqual(self.recorded(app(starts))["theme"], "")
		self.assertEqual(self.recorded(app(holds))["theme"], "light")

	def check_flows(self, files: dict) -> dict:
		prototype_files.write_files(
			self.doc.name, [{"path": path, "content": content} for path, content in files.items()]
		)
		frappe.db.commit()
		with set_user(self.doc.owner):
			return tools.do_check({"prototype": self.doc.slug, "flows": True})

	def test_an_agent_is_told_that_its_flows_play(self):
		answer = self.check_flows({**LIVE, "src/flows/answer.ts": FLOW})

		self.assertEqual(answer.structured["status"], "ok", answer.text)
		self.assertEqual(
			answer.structured["flows"],
			[{"name": "Answer a leave request", "file": "src/flows/answer.ts", "steps": 4, "decisions": 1}],
		)
		self.assertIn("flows: 1 played, 0 problem(s)", answer.text)

	def test_an_agent_is_told_which_step_broke_and_what_is_on_the_page(self):
		answer = self.check_flows(
			{
				**LIVE,
				"src/flows/answer.ts": FLOW.replace("click: 'Reject'", "click: 'Refuse'"),
				"src/flows/none.ts": "throw new Error('no flow here')",
			}
		)

		self.assertEqual(answer.structured["status"], "errors")
		(broken, silent) = answer.structured["flow_problems"]
		self.assertIn("src/flows/answer.ts: Step", broken)
		self.assertIn("Refuse", broken)
		self.assertIn("Approve", broken)
		self.assertIn("src/flows/none.ts does not load: no flow here", silent)

	def test_a_check_of_flows_gives_the_browser_slot_back(self):
		with patch.object(checkd, "record", return_value={"status": "busy", "errors": []}):
			for _ in range(2):
				with (
					set_user(self.doc.owner),
					self.assertRaisesRegex(frappe.ValidationError, "could not be played"),
				):
					tools.do_check({"prototype": self.doc.slug, "flows": True})

	def test_a_tree_that_does_not_open_says_why(self):
		prototype_files.write_files(
			self.doc.name,
			[
				{"path": "src/App.vue", "content": "<template><div></template>"},
				{"path": "src/router.ts", "content": "export default []"},
			],
		)
		frappe.db.commit()

		self.assertEqual(maps.record(self.doc.name), "")
		self.assertIn("src/App.vue", maps.state(self.doc.name)["error"])
