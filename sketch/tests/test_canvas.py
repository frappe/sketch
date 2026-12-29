# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The Canvas on a real site, in a real browser: the ways into it, and what people do there that is saved.

`canvas.mjs` drives the owner, an invited editor, a reader and a Guest. The recording the canvas shows is written here
(checkd's own are in `test_maps.py`), so the options have one grey picture each. What is checked is everything after
that: the links of the first canvas and the Demo card land on the right thing; Make default, Keep only this and Delete
variant ask what they should, change the file and are undone; nobody is offered what they may not do; and a comment and
a note stay on the tile they were left on.

Screenshots go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the built frontend is
absent. A skip is not a pass.
"""

import itertools
import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user

from sketch import api, maps, versions
from sketch.tests import utils
from sketch.tests.test_maps import PICTURE, listed, screen, step
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import MAP_HTML

SCRIPT = "canvas.mjs"


def page(name: str, slots: list[str], more: str = "") -> str:
	templates = "".join(f"      <template #{key}><p>{key} here</p></template>\n" for key in slots)
	return (
		"<script setup>\nimport { Variants } from 'sketch:variants'\n</script>\n\n<template>\n  <div class='p-8'>\n"
		f"    <Variants name='{name}'{more}>\n{templates}    </Variants>\n  </div>\n</template>\n"
	)


SPEND = ["totals", "bars", "timeline", "table"]
LAYOUT = ["compact", "roomy"]
HOME = page("Spend summary", SPEND, " branches='timeline: bars'")
TWO = page("Layout", LAYOUT)
LEADS = (
	"<script setup>\nimport { useDemoState } from 'sketch:variants'\n"
	"const data = useDemoState('Data', ['Full', 'Empty'])\n</script>\n\n"
	"<template>\n  <h1 class='p-8'>Leads: {{ data }}</h1>\n</template>\n"
)
ROUTES = [("/", "Home"), ("/two", "Two"), ("/leads", "Leads")]
TREE = {
	"src/App.vue": "<script setup>\nimport { RouterView } from 'vue-router'\n</script>\n\n<template>\n  <RouterView />\n</template>\n",
	"src/pages/Home.vue": HOME,
	"src/pages/Two.vue": TWO,
	"src/pages/Leads.vue": LEADS,
	"src/router.ts": (
		"import type { RouteRecordRaw } from 'vue-router'\n"
		+ "".join(f"import {t} from './pages/{t}.vue'\n" for _, t in ROUTES)
		+ "\nconst routes: RouteRecordRaw[] = [\n"
		+ "".join(
			f"  {{ path: '{p}', name: '{t}', component: {t}, meta: {{ title: '{t}' }} }},\n"
			for p, t in ROUTES
		)
		+ "]\n\nexport default routes\n"
	),
}


def option_set(
	key: str,
	mark: str,
	name: str,
	at: str,
	file: str,
	route: str,
	options: list[str],
	takes: dict | None = None,
) -> dict:
	"""A set as the recorder writes it (runtime/record/types.ts OptionSet), `mark` being its own for the file.

	Where a worker runs, checkd records the prototype again after a change, and its tiles have to be the same ones.
	"""
	return {
		"id": f"var:{key}-{mark}",
		"key": key,
		"name": name,
		"file": file,
		"page": route,
		"screen": at,
		"under": "",
		"part": None,
		"options": [
			{
				"value": o,
				"label": o.title(),
				"author": "",
				"isDefault": i == 0,
				"from": (takes or {}).get(o, ""),
				"pic": f"var:{key}-{mark}:{o}",
				"path": route if i == 0 else f"{route}?v={key}.{o}",
				# `table` stands for one that is only there after a click.
				**({"live": True} if o != "table" else {}),
			}
			for i, o in enumerate(options)
		],
	}


SETS = [
	option_set(
		"spend-summary",
		"xof4",
		"Spend summary",
		"home",
		"src/pages/Home.vue",
		"/",
		SPEND,
		{"timeline": "bars"},
	),
	option_set("layout", "ijc3", "Layout", "two", "src/pages/Two.vue", "/two", LAYOUT),
	option_set("layout", "b2c3", "Layout", "home", "src/components/Side.vue", "/", LAYOUT),
	option_set("old-card", "zz9a", "Old card", "home", "src/components/Old.vue", "/", ["plain", "boxed"]),
	option_set(
		"panel",
		"p4rt",
		"Panel",
		"leads",
		"src/components/Panel.vue",
		"/leads",
		["big", "small", "plain", "lost"],
	),
]
for left_over in SETS[-2]["options"]:
	left_over |= {"why": "No page of the prototype uses it.", "reason": "no-page"}
#: A set whose options have sizes of their own, on the page of ON_THE_PAGE: a card as large as the panel, one as large as
#: the button in it, the same without being a card, and one that could not be drawn.
SETS[-1]["part"] = [320, 200, 640, 400]
for option, more in zip(
	SETS[-1]["options"],
	(
		{"part": [320, 200, 640, 400], "card": [16, 16, 16, 16]},
		{"part": [560, 360, 160, 80], "card": [8, 8, 0, 0]},
		{"part": [560, 360, 160, 80]},
		{"why": "It could not be drawn."},
	),
	strict=True,
):
	option |= more
#: A small card in a set with a larger one, and two buttons alike on it (TWO_ALIKE).
SETS.append(
	option_set("edits", "e2e2", "Edits", "leads", "src/components/Edits.vue", "/leads", ["wide", "small"])
)
SETS[-1]["part"] = [300, 200, 600, 400]
for option, part in zip(SETS[-1]["options"], ([300, 200, 600, 400], [300, 200, 300, 300]), strict=True):
	option |= {"part": part, "card": [8, 8, 8, 8]}
STATES = [
	{
		"screen": "home",
		"kind": "state",
		"name": "Data",
		"key": "data@layout-roomy",
		"option": "Empty",
		"app": False,
		"pic": "st:layout-b2c3:roomy:data:empty",
		"path": "/?v=layout.roomy&s=data.empty",
		"set": "var:layout-b2c3",
		"of": "roomy",
	},
	{
		"screen": "leads",
		"kind": "state",
		"name": "Data",
		"key": "data",
		"option": "Empty",
		"app": False,
		"pic": "st:leads:data:empty",
		"path": "/leads?s=data.empty",
	},
	{
		"screen": "home",
		"kind": "state",
		"name": "Data",
		"key": "data@spend-summary-totals",
		"option": "Empty",
		"app": False,
		"pic": "st:spend-summary-xof4:totals:data:empty",
		"path": "/?s=data.empty",
		"set": "var:spend-summary-xof4",
		"of": "totals",
	},
]


FLOW = {
	"id": "go",
	"name": "Go",
	"source": "found",
	"main": 3,
	"steps": [
		step("One"),
		step("Two", "two") | {"at": {"x": 500, "y": 300, "w": 120, "h": 32, "r": 8}},
		step("Three", "leads") | {"at": {"x": 40, "y": 40, "w": 120, "h": 32, "r": 8}},
	],
	"forks": [],
}


#: What is on every picture: a panel, and a button in it, in the middle of the page.
ON_THE_PAGE = [
	["0.0", 320, 200, 640, 400, "section", "Rows Save", ""],
	["0.0.1", 560, 360, 160, 80, "button", "Save", ""],
]
#: Two buttons with the same words, side by side.
TWO_ALIKE = [
	["0.0.0", 350, 300, 50, 30, "button", "Edit", ""],
	["0.0.1", 413, 300, 50, 30, "button", "Edit", ""],
]


def record(name: str) -> None:
	"""A recording of TREE as it is now, on disk as checkd's would be."""
	screens = [screen("home", route="/", path="/"), screen("two"), screen("leads")]
	# A picture is only kept when something the first part drew has it, so the last step has the second one.
	pics = {s["id"]: [0, 0] for s in screens} | {f"flow:go:{i}": [i // 2] * 2 for i in range(3)}
	answer = {
		"files": {
			"0-s": PICTURE,
			"0-e": listed(ON_THE_PAGE),
			"1-s": PICTURE,
			"1-e": listed(TWO_ALIKE),
		},
		"map": {
			"v": 1,
			"size": {"w": 1280, "h": 800},
			"home": "home",
			"screens": screens,
			"areas": [{"name": "All", "ids": [s["id"] for s in screens]}],
			"links": [],
			"flows": [FLOW],
			"pics": pics,
		},
	}
	stamp = maps.store(name, answer, maps.revision(name))
	path = os.path.join(maps.map_dir(name), stamp, maps.MAP)
	with open(path, encoding="utf-8") as handle:
		kept = json.load(handle)
	kept.update(sets=SETS, states=STATES)
	kept["pics"].update(
		{o["pic"]: [int(s["key"] == "edits")] * 2 for s in SETS for o in s["options"] if "why" not in o}
		| {s["pic"]: [0, 0] for s in STATES}
	)
	with open(path, "w", encoding="utf-8") as handle:
		json.dump(kept, handle)


class TestCanvas(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *MAP_HTML)):
			reason = "the frontend is not built, so there is no canvas page"
		if reason:
			raise unittest.SkipTest(reason)

		people = {who: utils.make_user(f"cnv{who}", f"d2tcnv{who}") for who in ("owner", "editor", "reader")}
		for user in people.values():
			cls.addClassCleanup(utils.drop_user, user)
		cls.doc = utils.make_prototype(people["owner"], "d2t-canvas", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		versions.record_created(cls.doc, "Created")
		with set_user(people["owner"]):
			api.invite_editor(cls.doc.slug, utils.username_of(people["editor"]))
		record(cls.doc.name)
		frappe.db.commit()

		sids = {}
		for who, user in people.items():
			sids[who], token = open_session(user)
			cls.addClassCleanup(delete_session, sids[who])
			if who == "owner":
				csrf = token
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-canvas-")
		os.makedirs(shots, exist_ok=True)
		about = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"viewer": f"/u/{utils.username_of(people['owner'])}/{cls.doc.slug}",
			"slug": cls.doc.slug,
			"name": cls.doc.name,
			"sids": sids,
			"csrf": csrf,
			"shots": shots,
		}
		run = utils.run_node(SCRIPT, f"{utils.playwright_root()}/playwright/index.mjs", json.dumps(about))
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def test_an_option_stands_under_the_one_it_came_from(self):
		"""`timeline` is a take on `bars`: right under it, with one line between them."""
		self.assertEqual(self.answer["tree"], {"under": True, "line": 1}, self.say())

	def test_every_way_in_lands_on_the_thing_it_names(self):
		"""view, pick and tile of the canvas's address after each link."""
		for link, expected in {
			"set": ["variants", "var:layout-ijc3", None],
			"option": ["variants", "var:spend-summary-xof4", "var:spend-summary-xof4:bars"],
			"page": ["states", "leads", None],
			"typed": ["variants", "var:layout-ijc3", None],
			"demo": ["variants", "var:spend-summary-xof4", None],
			"demoStates": ["states", "leads", None],
			# The button shows every screen, with none picked: it goes to the page the person was on, and back to it.
			"pill": [None, None, None],
		}.items():
			with self.subTest(link=link):
				self.assertEqual(self.answer["links"][link], expected, self.say())

	def test_the_button_leads_back_to_the_page_it_was_pressed_on(self):
		self.assertTrue(self.answer["pillBack"].endswith("#/two"), self.say())

	def test_the_canvas_opens_round_the_screen_it_was_opened_from(self):
		"""Each screen is in the middle at the same size, but for the first one, which stands at the top."""
		home, two, leads = (self.answer["openedAt"][s] for s in ("home", "two", "leads"))
		self.assertEqual(
			(two["x"], two["y"], two["width"]), (leads["x"], leads["y"], leads["width"]), self.say()
		)
		self.assertAlmostEqual(two["width"], 400, delta=4, msg="at full size")
		self.assertEqual((home["x"], home["width"]), (two["x"], two["width"]), self.say())
		self.assertLess(home["top"], two["top"], self.say())
		self.assertGreaterEqual(home["top"], 0, self.say())

	def test_it_opens_at_the_same_place_when_its_styles_are_late(self):
		"""It measures its room, and Safari can run its script before its style sheets are in."""
		self.assertIn("chromium", self.answer["opens"], self.say())
		for engine, views in self.answer["opens"].items():
			for view, (at_once, late) in views.items():
				with self.subTest(engine=engine, view=view):
					self.assertEqual(late, at_once)

	def test_a_prototypes_own_canvas_in_its_address_is_left_alone(self):
		self.assertIn("#/two?canvas=blue", self.answer["ownCanvas"], self.say())

	def test_back_goes_to_the_option_that_is_selected(self):
		self.assertTrue(self.answer["back"].endswith("#/?v=spend-summary.bars"), self.say())

	def test_make_default_is_written_and_undone(self):
		self.assertEqual(self.answer["madeDefault"]["badge"], ["Bars"], self.say())
		self.assertNotEqual(self.answer["madeDefault"]["source"], HOME, self.say())
		self.assertEqual(
			self.answer["defaultUndone"],
			{"badge": ["Totals"], "source": HOME, "links": ["/", "/?s=data.empty"]},
			self.say(),
		)

	def test_the_option_that_was_the_default_is_named_in_its_address(self):
		self.assertEqual(
			self.answer["madeDefault"]["links"],
			["/?v=spend-summary.totals", "/?s=data.empty&v=spend-summary.totals"],
			self.say(),
		)

	def test_a_set_of_the_same_name_in_another_file_is_left_alone(self):
		self.assertEqual(
			self.answer["sameName"],
			{
				"own": True,
				"other": False,
				"defaults": ["var:layout-b2c3:compact", "var:layout-ijc3:roomy"],
				# Listed as open: before the delete, after it, and after Undo.
				"open": [1, 0, 1],
			},
			self.say(),
		)

	def test_delete_asks_and_is_undone(self):
		d = self.answer["delete"]
		self.assertEqual(d["title"], "Delete “Bars”?", self.say())
		self.assertIn(
			"This removes it from Spend summary. You can undo right after. 1 comment on Bars will be marked resolved.",
			d["words"],
			self.say(),
		)
		self.assertIn("Its branch stays and moves up a level.", d["words"], self.say())
		self.assertEqual(d["focused"], "Cancel", self.say())
		self.assertTrue(d["escapeCancels"], self.say())
		self.assertEqual(self.answer["deleteKey"], ["Delete “Bars”?"] * 2, self.say())
		self.assertEqual(self.answer["typed"], ["b", 1], self.say())
		self.assertEqual(self.answer["deleted"]["tiles"], ["Totals", "Timeline", "Table"], self.say())
		self.assertNotIn("#bars", self.answer["deleted"]["source"], self.say())
		self.assertEqual(
			self.answer["deleteUndone"],
			{"tiles": ["Totals", "Bars", "Timeline", "Table"], "source": HOME},
			self.say(),
		)

	def test_keep_only_this_asks_and_is_undone(self):
		k = self.answer["keep"]
		self.assertEqual(k["title"], "Keep only “Totals”?", self.say())
		self.assertIn(
			"This removes the other 3 options from Spend summary. You can undo right after. 1 comment on Bars will be marked resolved.",
			k["words"],
			self.say(),
		)
		self.assertEqual(self.answer["kept"]["tiles"], ["Totals"], self.say())
		self.assertEqual(
			self.answer["keepUndone"],
			{"tiles": ["Totals", "Bars", "Timeline", "Table"], "source": HOME},
			self.say(),
		)

	def test_nobody_is_offered_what_they_may_not_do(self):
		change = {"Make default", "Keep only this", "Delete variant"}
		self.assertTrue(change <= set(self.answer["menus"]["owner"]), self.say())
		for who, tools in {
			"editor": ["Select", "Comment", "Note"],
			"reader": ["Select", "Comment"],
			"guest": [],
		}.items():
			with self.subTest(who=who):
				self.assertFalse(change & set(self.answer["menus"][who]), self.say())
				self.assertEqual(self.answer["tools"][who], tools, self.say())

	def test_a_comment_stays_on_its_tile_and_its_link_opens_it(self):
		anchor = self.answer["thread"]["anchor"]
		self.assertEqual(
			(anchor["tile"]["kind"], anchor["tile"]["groupKey"], anchor["tile"]["option"]),
			("set", "spend-summary", "bars"),
			self.say(),
		)
		self.assertEqual(
			self.answer["commentLink"]["place"], ["variants", "var:spend-summary-xof4", None], self.say()
		)
		self.assertIn("Too busy for a summary", self.answer["commentLink"]["box"], self.say())

	def test_a_comment_on_a_step_the_recording_lacks_stays_open(self):
		"""Nobody knows that the step has gone. An option that is not there has gone, and its comment is resolved."""
		found = self.answer["unknown"]
		self.assertEqual((found["count"], found["gone"]), ("Comments · 5", 0), self.say())
		self.assertEqual(found["On a flow that is not there"]["open"], 1, self.say())
		# It is where the step was.
		self.assertEqual(
			found["On a step with another name"],
			{"place": ["flows", "go", None], "open": 1, "pins": 1},
			self.say(),
		)

	def test_a_comment_finds_its_set_from_any_page_and_no_other_of_that_name(self):
		self.assertEqual(
			self.answer["elsewhere"],
			[
				"On a flow that is not there",
				"On a step with another name",
				"On an option seen on another page",
				"On its state seen on another page",
			],
			self.say(),
		)

	def test_a_note_is_saved_for_the_agent(self):
		notes = self.answer["notes"]
		self.assertEqual([n["note"] for n in notes], ["Shorter rows please"], self.say())
		self.assertEqual(notes[0]["tile"]["option"], "roomy", self.say())

	def test_a_note_is_on_the_element_that_was_clicked_and_goes_where_it_goes(self):
		(note,) = self.answer["notes"]
		on = note["target"]
		self.assertEqual((on["tag"], on["text"]), ("button", "Save"), self.say())
		aim = self.answer["aim"]
		for side, want in {"x": 560 / 1280, "y": 360 / 800, "w": 160 / 1280, "h": 80 / 800}.items():
			self.assertAlmostEqual(aim[side], want, delta=0.02, msg=self.say())
		self.assertIn('On button "Save"', self.answer["notePrompt"], self.say())
		# The page is laid out anew: the button is in another place of the tree, at the top left.
		before, after = self.answer["pin"]["before"], self.answer["pin"]["after"]
		self.assertAlmostEqual(before["x"], 0.5, delta=0.02, msg=self.say())
		self.assertAlmostEqual(after["x"], 160 / 1280, delta=0.02, msg=self.say())
		self.assertAlmostEqual(after["y"], 80 / 800, delta=0.02, msg=self.say())

	def test_a_note_that_was_not_saved_keeps_its_words(self):
		"""How many pins say so, and how many boxes are open, after another view, another tool and Cancel."""
		self.assertEqual(
			self.answer["drafts"],
			{
				"view": [1, 0],
				"words": "Half a thought",
				"tool": [1, 0],
				"edit": [1, 0],
				"edited": "Shorter rows please and wider",
				"cancelled": [1, 0],
				"cleared": [1, 0, "Shorter rows please and wider"],
				"sent": [1, 0],
			},
			self.say(),
		)

	def test_the_control_that_glows_goes_to_the_next_step(self):
		self.assertEqual(
			self.answer["glow"],
			["Preview of 1 · One", "Preview of 2 · Two", "Preview of 3 · Three"],
			self.say(),
		)

	def test_the_glow_is_even_round_its_control(self):
		on = self.answer["round"]
		for gap in on["gaps"]:
			self.assertAlmostEqual(gap, 3, delta=0.1, msg=self.say())
		# On whole pixels, so the browser does not move the picture under it.
		for side in on["page"]:
			self.assertAlmostEqual(side, round(side), delta=0.01, msg=self.say())

	def test_an_enlarged_option_is_the_page_itself(self):
		self.assertEqual(
			self.answer["live"]["bars"], {"is": True, "words": "bars here", "frames": 1}, self.say()
		)

	def test_an_option_behind_a_click_stays_a_picture(self):
		self.assertEqual(self.answer["live"]["table"], {"is": False, "words": "", "frames": 0}, self.say())

	def test_a_tile_is_as_large_as_its_option(self):
		"""All of a set by one scale. One that is no card has the page around it, as one without a picture has."""
		for view in ("open", "overview"):
			tiles = self.answer["fitted"][view]
			by = tiles["big"]["w"] / 640
			for option, (w, h) in {
				"big": (640, 400),
				"small": (160, 80),
				"plain": (208, 128),
				"lost": (688, 448),
			}.items():
				with self.subTest(view=view, option=option):
					self.assertAlmostEqual(tiles[option]["w"], w * by, delta=0.5, msg=self.say())
					self.assertAlmostEqual(tiles[option]["h"], h * by, delta=0.5, msg=self.say())

	def test_the_others_stay_as_large_when_the_largest_is_gone(self):
		was, now = self.answer["fitted"]["open"], self.answer["fitted"]["without"]
		self.assertEqual(now.keys(), {"small", "plain", "lost"}, self.say())
		for option in ("small", "plain"):
			for side in ("w", "h"):
				self.assertAlmostEqual(now[option][side], was[option][side], delta=0.5, msg=self.say())

	def test_a_card_has_its_own_corners_and_no_edge_of_ours(self):
		tiles = self.answer["fitted"]["open"]
		by = tiles["big"]["w"] / 640
		for corner, want in zip(tiles["small"]["corners"], (8, 8, 0, 0), strict=True):
			self.assertAlmostEqual(corner, want * by, delta=0.1, msg=self.say())
		self.assertEqual(
			{option: tile["edge"] for option, tile in tiles.items()},
			{"big": False, "small": False, "plain": True, "lost": True},
			self.say(),
		)

	def test_the_tiles_of_a_row_are_in_line_and_the_next_row_is_under_the_tallest(self):
		tiles = self.answer["fitted"]["open"]
		rows = {}
		for tile in tiles.values():
			rows.setdefault(round(tile["y"]), []).append(tile)
		self.assertGreater(len(rows), 1, self.say())
		tops = sorted(rows)
		for above, under in itertools.pairwise(tops):
			# Its name and the gap.
			self.assertAlmostEqual(
				under - max(t["y"] + t["h"] for t in rows[above]), 52, delta=1, msg=self.say()
			)
		for row in rows.values():
			for left, right in itertools.pairwise(row):
				self.assertGreaterEqual(right["x"], left["x"] + max(left["w"], left["name"]), self.say())
		self.assertGreaterEqual(tiles["small"]["name"], 160, self.say())

	def test_a_pin_on_a_tile_of_its_own_size_is_on_its_element(self):
		"""The middle of the button, which is the middle of the panel."""
		self.assertEqual(self.answer["fitted"]["target"], "Save", self.say())
		for side in ("x", "y"):
			self.assertAlmostEqual(self.answer["fitted"]["pin"][side], 0.5, delta=0.02, msg=self.say())

	def test_a_pin_stays_on_its_button_and_not_on_one_like_it(self):
		"""Both are 40px lower now, and neither has the place in the page it had: the nearer one is the same one."""
		left, _right = (((x + w / 2 - 300) / 300, (y + h / 2 - 200) / 300) for _, x, y, w, h, *_ in TWO_ALIKE)
		for side, want in zip(("x", "y"), left, strict=True):
			self.assertAlmostEqual(self.answer["fitted"]["moved"][side], want, delta=0.02, msg=self.say())

	def test_the_arrow_keys_go_along_the_row_and_to_the_next(self):
		self.assertEqual(self.answer["fitted"]["keys"], ["small", "big", "lost"], self.say())

	def test_two_options_are_compared_at_one_scale(self):
		big, small = self.answer["fitted"]["compared"]
		self.assertAlmostEqual(small["w"] / big["w"], 160 / 640, delta=0.01, msg=self.say())
		self.assertAlmostEqual(small["y"], big["y"], delta=0.5, msg=self.say())

	def test_a_set_no_page_has_is_off_the_canvas_and_at_the_end_of_the_list(self):
		self.assertEqual(
			self.answer["unused"],
			{
				"all": "5",
				"tiles": 0,
				"folded": True,
				"opened": ["Not used on any page · 1", "Old card"],
				"picked": 2,
			},
			self.say(),
		)

	def test_the_rail_opens_a_collapsed_panel_and_leaves_the_canvas_where_it_was(self):
		"""With the panel open, the same button goes up to all of them."""
		self.assertEqual(
			self.answer["reopened"],
			{
				"variants": {"pick": "var:spend-summary-xof4", "shown": True, "again": None},
				"states": {"pick": "leads", "shown": True, "again": None},
			},
			self.say(),
		)

	def test_a_tweak_is_listed_and_opens_on_its_page(self):
		self.assertIn("compact here", self.answer["tweaks"]["list"], self.say())
		self.assertEqual(self.answer["tweaks"]["opened"], "#/two", self.say())

	def test_no_page_threw(self):
		self.assertEqual(self.answer["errors"], [], self.say())
