# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The map of a Prototype: what is kept of a recording, who may read it, and when it is made again.

`TestMapClean` is the gate: a recording comes out of a page that ran a
stranger's code, so only what `maps.clean` recognises is kept.
`TestMapStore` is the disk, `TestMapState` is when a recording is due and who
may ask for one, `TestMapAccess` is the door, and `TestMapRecording` makes one
real recording. Only the last two need a server, checkd or a Runtime.
"""

import base64
import json
import os
import time
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, set_user
from PIL import Image

from sketch import checkd, maps, prototype_files, versions, viewer_api
from sketch.mcp import tools
from sketch.tests import utils

WEBP = b"RIFF\x1a\x00\x00\x00WEBPVP8L\x0d\x00\x00\x00\x2f\x00\x00\x00\x10\x07\x10\x11\x11\x88\x88\xfe\x07\x00"
PICTURE = base64.b64encode(WEBP).decode()
FILES = {f"{number}-{size}": PICTURE for number in range(3) for size in ("s", "l")}

TREE = {"src/App.vue": "<template><h1>hello</h1></template>\n"}


def screen(key: str, **more) -> dict:
	return {"id": key, "name": key.title(), "route": f"/{key}", "path": f"/{key}", "area": "", "parent": "", "linked": True, **more}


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
			"title": "Leave",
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
					"steps": [step("Opens it"), step("Approved", at="request"), step("Rejected", at="request")],
					"forks": [
						{"after": 0, "question": "Approve or reject?", "first": "Approve", "paths": [{"label": "Reject", "from": 2, "count": 1}]}
					],
				}
			],
			"problems": [],
			"pics": {"home": [0, 1], "request": [2, 2], "flow:answer:0": [0, 1]},
			**more,
		},
	}


class TestMapClean(IntegrationTestCase):
	"""What is kept of an answer that a Prototype's own page put together."""

	def clean(self, **more) -> dict:
		return maps.clean(recorded(**more)["map"], maps.pictures(FILES))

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
		bad = [{"after": 0, "paths": [{"label": "x", "from": start, "count": count}]} for start, count in ((2, 9), (0, 1), (-1, 1), (3, 1))]
		bad.append({"after": 7, "paths": [{"label": "x", "from": 2, "count": 1}]})
		flow = {**recorded()["map"]["flows"][0], "forks": bad}

		self.assertEqual(self.clean(flows=[flow])["flows"][0]["forks"], [])

	def test_a_step_has_one_decision_after_it(self):
		flow = recorded()["map"]["flows"][0]
		(kept,) = self.clean(flows=[{**flow, "forks": flow["forks"] * 2}])["flows"]
		self.assertEqual(len(kept["forks"]), 1)

	def test_a_way_that_only_goes_back_has_no_steps(self):
		fork = {"after": 1, "question": "Sure?", "first": "Yes", "paths": [{"label": "No", "from": 3, "count": 0, "back": 0}]}
		flow = {**recorded()["map"]["flows"][0], "forks": [fork]}

		self.assertEqual(self.clean(flows=[flow])["flows"][0]["forks"][0]["paths"][0]["back"], 0)

	def test_the_place_to_press_is_five_whole_numbers_or_nothing(self):
		steps = [step("a", at=None) | {"at": {"x": 1.6, "y": 2, "w": 3, "h": 4, "r": 5}}, step("b") | {"at": {"x": "1"}}, step("c") | {"at": 7}]
		flow = {**recorded()["map"]["flows"][0], "steps": steps, "main": 3, "forks": []}
		kept = self.clean(flows=[flow])["flows"][0]["steps"]

		self.assertEqual(kept[0]["at"], {"x": 1, "y": 2, "w": 3, "h": 4, "r": 5})
		self.assertNotIn("at", kept[1])
		self.assertNotIn("at", kept[2])

	def test_a_picture_nobody_sent_is_not_named(self):
		kept = self.clean(pics={"home": [0, 9], "request": [True, 1], "flow:answer:0": [0, 1], "other": [0, 1]})

		self.assertEqual(kept["pics"], {"flow:answer:0": [0, 1]})

	def test_what_scrolls_is_kept_only_with_its_picture(self):
		part = {"at": [0, 48, 1280, 752], "top": 0, "full": 2000, "pics": [0, 1], "html": "<b>"}
		kept = maps.clean(
			{**recorded()["map"], "tall": {"home": {"parts": [part, {**part, "pics": [0, 7]}, {**part, "at": [0, 0, 0, 9]}], "over": [[0, 0, 9, 9], "x"]}, "gone": {"parts": [part]}}},
			{key: WEBP for key in ("0-s", "0-l", "1-s", "1-l", "2-s", "2-l", "0-t", "1-t")},
		)

		self.assertEqual(kept["tall"], {"home": {"over": [[0, 0, 9, 9]], "parts": [{key: part[key] for key in ("at", "top", "full", "pics")}]}})

	def test_nonsense_of_every_shape_is_an_empty_map(self):
		for raw in ({}, {"screens": "x", "areas": 4, "links": {}, "flows": [1, None], "pics": [], "problems": {}, "size": []}):
			kept = maps.clean(raw, {})
			self.assertEqual((kept["screens"], kept["flows"], kept["links"], kept["pics"]), ([], [], [], {}))

	def test_half_an_emoji_is_dropped(self):
		found = self.clean(title="Leave \ud83d", screens=[screen("home", name="\udc00Home")])
		self.assertEqual((found["title"], found["screens"][0]["name"]), ("Leave ", "Home"))

	def test_long_words_are_cut(self):
		kept = self.clean(screens=[screen("home", name="x" * 5000, path="y" * 5000)])

		self.assertEqual(len(kept["screens"][0]["name"]), 120)
		self.assertEqual(len(kept["screens"][0]["path"]), 500)

	def test_only_a_webp_is_a_picture(self):
		page = base64.b64encode(b"<script>alert(1)</script>").decode()
		given = {"0-s": PICTURE, "1-s": page, "2-s": "not base64!", "../x-s": PICTURE, "3-m": PICTURE, "4-s": 5}

		self.assertEqual(maps.pictures(given), {"0-s": WEBP})
		self.assertEqual(maps.pictures([1]), {})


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
		prototype_files.write_files(self.doc.name, [{"path": "src/App.vue", "content": f"<!-- {time.time_ns()} -->"}])


class TestMapStore(MapCase):
	suffix = "mapstore"

	def test_a_recording_is_a_folder_of_its_own(self):
		stamp = self.store()

		with open(maps.file_path(self.doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			self.assertEqual(json.load(handle)["title"], "Leave")
		with open(maps.file_path(self.doc.name, stamp, "1-l.webp"), "rb") as handle:
			self.assertEqual(handle.read(), WEBP)

	def test_the_map_before_stays_for_the_pages_that_show_it_and_older_ones_go(self):
		first, second, third = self.store(), self.store(), self.store()

		folders = [entry for entry in os.listdir(maps.map_dir(self.doc.name)) if entry.isdigit()]
		self.assertEqual(sorted(folders), [second, third])
		self.assertNotIn(first, folders)
		self.assertEqual(maps.meta(self.doc.name)["stamp"], third)

	def test_a_recording_with_no_screen_is_not_a_map(self):
		self.assertEqual(maps.store(self.doc.name, recorded(screens=[]), "rev"), "")
		self.assertEqual(maps.meta(self.doc.name), {})

	def test_only_the_names_it_writes_are_files(self):
		for stamp, name in (("1", "map.json"), ("..", "map.json"), ("1" * 19, "meta.json"), ("1" * 19, "../meta.json"), ("1" * 19, "1-x.webp"), ("1" * 19, "1-s.png")):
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
		with patch.object(maps, "RECORDER", maps.RECORDER + 1):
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
		now = self.record({"status": "compile-failed", "errors": [{"file": "src/App.vue", "message": "no closing tag"}]})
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

		with patch.object(maps, "RECORDER", maps.RECORDER + 1):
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
		with patch.object(json, "dump", side_effect=OSError("disk full")), patch.object(maps, "_save_meta") as save:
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
		with patch.object(maps, "recording", side_effect=lambda name: name == self.doc.name), patch.object(frappe, "enqueue") as enqueue:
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
		prototype_files.write_files(self.doc.name, [{"path": "src/flows/ask.ts", "content": "export default {}"}])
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
		frappe.db.set_value("Sketch Prototype", self.doc.name, "is_public", 1)
		self.record({"status": "boot-failed", "errors": []})

		with patch.object(maps, "request_refresh", return_value=True):
			for user in (reader, "Guest"):
				with set_user(user), self.assertRaises(frappe.PermissionError):
					viewer_api.record_map(self.doc.name)
			with set_user(self.user):
				now = viewer_api.record_map(self.doc.name)
		self.assertEqual((now["state"], now["recording"]), ("missing", True))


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

		self.assertEqual((answer.status_code, answer.json()["title"]), (200, "Leave"))
		self.assertEqual((picture.status_code, picture.content), (200, WEBP))
		self.assertEqual(picture.headers["content-type"], "image/webp")
		self.assertEqual(picture.headers["cache-control"], "public, max-age=600")
		self.assertEqual(self.get("/m/d2tmapdoor/d2t-map-public/state.json").json()["state"], "fresh")

	def test_a_private_map_is_not_there_for_anyone_else(self):
		stamp = self.docs["d2t-map-private"]
		for path in (f"{stamp}/map.json", f"{stamp}/0-s.webp", "state.json"):
			self.assertEqual(self.get(f"/m/d2tmapdoor/d2t-map-private/{path}").status_code, 404)
			mine = self.get(f"/m/d2tmapdoor/d2t-map-private/{path}", headers=utils.api_auth_header(self.user))
			self.assertEqual(mine.status_code, 200)
			self.assertNotIn("public", mine.headers["cache-control"])

	def test_the_sidecar_and_odd_names_are_not_there(self):
		stamp = self.docs["d2t-map-public"]
		for path in ("meta.json", f"{stamp}/meta.json", f"{stamp}/9-s.webp", "x/map.json", f"{stamp}/..%2Fmeta.json"):
			self.assertEqual(self.get(f"/m/d2tmapdoor/d2t-map-public/{path}").status_code, 404)

	def test_the_map_page_carries_no_source_and_is_not_framed(self):
		answer = self.get("/u/d2tmapdoor/d2t-map-public?map=1")

		self.assertEqual(answer.status_code, 200)
		self.assertNotIn(TREE["src/App.vue"].strip(), answer.text)
		self.assertIn("frame-ancestors 'none'", answer.headers["content-security-policy"])
		boot = utils.shell_slot(answer.text)
		self.assertEqual((boot["role"], boot["base"], boot["map"]["state"]), ("guest", "/m/d2tmapdoor/d2t-map-public/", "fresh"))
		self.assertEqual(boot["csrf_token"], "")
		self.assertEqual(self.get("/u/d2tmapdoor/d2t-map-private?map=1").status_code, 404)

	def test_the_map_page_knows_who_may_comment_and_note(self):
		guest = utils.shell_slot(self.get("/u/d2tmapdoor/d2t-map-public?map=1").text)
		self.assertEqual((guest["me"], guest["sign_in"], guest["comments_open"], guest["badges"], guest["annotations"]), (None, True, 0, None, None))

		owner = utils.shell_slot(self.get("/u/d2tmapdoor/d2t-map-public?map=1", headers=utils.api_auth_header(self.user)).text)
		self.assertEqual((owner["role"], owner["me"]["username"], owner["sign_in"]), ("owner", "d2tmapdoor", False))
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


class TestMapRecording(MapCase):
	"""Real recordings, in checkd's browser."""

	suffix = "maplive"

	def setUp(self):
		utils.require_webserver()
		utils.require_checkd()
		utils.require_runtime()
		super().setUp()

	def recorded(self, files: dict) -> dict:
		prototype_files.write_files(self.doc.name, [{"path": path, "content": content} for path, content in files.items()])
		frappe.db.commit()
		stamp = maps.record(self.doc.name)
		self.assertTrue(stamp, maps.meta(self.doc.name))
		with open(maps.file_path(self.doc.name, stamp, "map.json"), encoding="utf-8") as handle:
			return json.load(handle)

	def test_the_screens_the_links_and_both_ways_of_a_decision_are_found(self):
		found = self.recorded(LIVE)

		self.assertEqual([s["name"] for s in found["screens"]], ["Home", "Request"])
		self.assertIn([found["screens"][0]["id"], found["screens"][1]["id"]], found["links"])
		(flow,) = [f for f in found["flows"] if f["forks"]]
		ways = {flow["forks"][0]["first"], *(p["label"] for p in flow["forks"][0]["paths"])}
		self.assertEqual(ways, {"Approve", "Reject"})
		self.assertTrue(all(s["id"] in found["pics"] for s in found["screens"]))

	def test_a_written_flow_is_shown_as_it_is_written(self):
		found = self.recorded({**LIVE, "src/flows/answer.ts": FLOW})

		(flow,) = found["flows"]
		self.assertEqual((flow["name"], flow["source"], flow["main"]), ("Answer a leave request", "written", 3))
		self.assertEqual([s["name"] for s in flow["steps"]][2:], ["Leave approved", "Leave rejected"])
		self.assertEqual(flow["forks"][0]["question"], "Approve the leave?")
		self.assertTrue(all("at" in s for s in flow["steps"][1:]))
		self.assertEqual(found["problems"], [])

	def test_a_file_of_nonsense_costs_its_own_steps_and_not_the_map(self):
		found = self.recorded({**LIVE, "src/flows/answer.ts": FLOW, "src/flows/odd.ts": ODD, "src/flows/none.ts": "export default [null, 7, { name: 1, steps: [null] }]"})

		self.assertEqual(len(found["screens"]), 2)
		flows = {flow["id"]: flow for flow in found["flows"]}
		self.assertFalse(any(s["problem"] for s in flows["answer"]["steps"]))
		said = "\n".join(found["problems"])
		for words in ("type takes text", "do takes go, click", "[[[", "the first, which carries on", "right after another one"):
			self.assertIn(words, said)

	def test_a_picture_has_the_styles_of_the_page_and_is_taken_after_its_transition(self):
		found = self.recorded(DARK_PAGE)

		number = found["pics"][found["home"]][0]
		with Image.open(maps.file_path(self.doc.name, maps.state(self.doc.name)["stamp"], f"{number}-s.webp")) as picture:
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
			with Image.open(maps.file_path(self.doc.name, maps.state(self.doc.name)["stamp"], picture)) as opened:
				grey = opened.convert("L")
				dark.append([grey.getpixel(at) < 60 for at in ((20, 10), (320, 200), (20, 75), (20, 200))])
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
		files = {**SCROLLED, "src/data.ts": people, "src/router.ts": router, "src/pages/Home.vue": "<template><h1>Home</h1></template>\n", "src/pages/Person.vue": person}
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
		page = page.replace("<template>", start, 1).replace("</template>", "</div></template>").replace("const said =", "const open = ref(false)\nconst said =")

		(flow,) = [f for f in self.recorded({**ASKING, "src/pages/Home.vue": page})["flows"] if f["steps"][1]["label"] == "New invite"]

		self.assertEqual([step["label"] for step in flow["steps"]], ["", "New invite", "Fill in", "Send invite"])

	def test_a_form_of_several_pages_is_followed_to_its_end(self):
		"""Every page has the same button, at one address."""
		page = (
			"<script setup lang='ts'>\nimport { ref } from 'vue'\nimport { useRouter } from 'vue-router'\nimport { Button, FormControl } from 'frappe-ui'\n"
			"const router = useRouter()\nconst at = ref(0)\nconst given = ref(['', '', 'Free'])\nconst titles = ['Basics', 'Venue', 'Tickets']\n"
			"function next() {\n  if (!given.value[at.value]) return\n  if (at.value === 2) router.push('/sent')\n  else at.value++\n}\n</script>\n"
			"<template><h1>{{ titles[at] }}</h1><FormControl :key='at' v-model='given[at]' :label='titles[at]' required />"
			"<Button variant='solid' :label=\"at === 2 ? 'Create event' : 'Continue'\" @click='next' /></template>\n"
		)
		router = ASKING["src/router.ts"].replace("export default [", "import Form from './pages/Form.vue'\nexport default [{ path: '/new', component: Form }, ")
		home = "<template><h1>Events</h1><router-link to='/new'>New event</router-link></template>\n"

		flows = self.recorded({**ASKING, "src/router.ts": router, "src/pages/Home.vue": home, "src/pages/Form.vue": page})["flows"]

		(flow,) = [f for f in flows if f["steps"][0]["screen"] == "home"]
		self.assertEqual([step["label"] for step in flow["steps"]], ["", "New event", "Fill in", "Continue", "Fill in", "Continue", "Create event"])
		self.assertEqual(flow["steps"][3]["name"], "Venue")
		self.assertEqual(flow["steps"][-1]["screen"], "sent")

	def test_the_rest_of_a_page_that_scrolls_is_kept_and_its_fixed_header_stays_out_of_it(self):
		found = self.recorded(SCROLLED)

		tall = found["tall"]["home"]
		(part,) = tall["parts"]
		self.assertEqual((part["at"], part["top"], part["full"]), ([0, 0, 1280, 800], 0, 3000))
		self.assertEqual(tall["over"], [[0, 0, 1280, 60]])
		with Image.open(maps.file_path(self.doc.name, maps.meta(self.doc.name)["stamp"], f"{part['pics'][0]}-t.webp")) as picture:
			seen = picture.convert("L")
		scale = seen.height / part["full"]
		self.assertGreater(seen.getpixel((640 * scale, 30 * scale)), 200)
		self.assertLess(seen.getpixel((50 * scale, 150 * scale)), 60)
		self.assertIn([440, 250, 400, 300], found["tall"]["flow:ask:1"]["over"])

	def test_the_theme_a_prototype_starts_in_is_not_the_only_one_it_has(self):
		def app(script: str) -> dict:
			page = f"<script setup lang='ts'>\nconst root = document.documentElement\n{script}\n</script>\n<template><RouterView /></template>\n"
			return {**LIVE, "src/App.vue": page}

		starts = "root.setAttribute('data-theme', 'light')"
		holds = "new MutationObserver(() => { if (root.dataset.theme !== 'light') root.dataset.theme = 'light' }).observe(root, { attributes: true })"
		self.assertEqual(self.recorded(app(starts))["theme"], "")
		self.assertEqual(self.recorded(app(holds))["theme"], "light")

	def check_flows(self, files: dict) -> dict:
		prototype_files.write_files(self.doc.name, [{"path": path, "content": content} for path, content in files.items()])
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
		answer = self.check_flows({**LIVE, "src/flows/answer.ts": FLOW.replace("click: 'Reject'", "click: 'Refuse'"), "src/flows/none.ts": "throw new Error('no flow here')"})

		self.assertEqual(answer.structured["status"], "errors")
		(broken, silent) = answer.structured["flow_problems"]
		self.assertIn("src/flows/answer.ts: Step", broken)
		self.assertIn("Refuse", broken)
		self.assertIn("Approve", broken)
		self.assertIn("src/flows/none.ts does not load: no flow here", silent)

	def test_a_check_of_flows_gives_the_browser_slot_back(self):
		with patch.object(checkd, "record", return_value={"status": "busy", "errors": []}):
			for _ in range(2):
				with set_user(self.doc.owner), self.assertRaisesRegex(frappe.ValidationError, "could not be played"):
					tools.do_check({"prototype": self.doc.slug, "flows": True})

	def test_a_tree_that_does_not_open_says_why(self):
		prototype_files.write_files(self.doc.name, [{"path": "src/App.vue", "content": "<template><div></template>"}, {"path": "src/router.ts", "content": "export default []"}])
		frappe.db.commit()

		self.assertEqual(maps.record(self.doc.name), "")
		self.assertIn("src/App.vue", maps.state(self.doc.name)["error"])
