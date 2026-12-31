# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who can do what at each of the four levels (`sketch.access`), over HTTP, as the browser asks.

`TABLE` is the whole promise. Every person tries every door at every level, so a door that
opens too wide and one that stays shut both fail with the person and the level named.
"""

import json
import re
import time

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import (
	access,
	api,
	drawn_files,
	maps,
	organisation,
	prototype_files,
	sharing,
	signature,
	thumbnails,
)
from sketch.mcp import tools
from sketch.tests import utils
from sketch.tests.test_comments import ANCHOR
from sketch.tests.test_maps import recorded
from sketch.tests.test_thumbnails import PIXEL_B64

DOMAIN = "example.com"
SLUG = "d2t-levels"
PATH = f"/u/d2tlvowner/{SLUG}"

GUEST, GUEST_LINK = "guest", "guest with the link"
STRANGER, STRANGER_LINK = "stranger", "stranger with the link"
COLLEAGUE, UNCONFIRMED = "colleague", "same domain, unconfirmed"
EDITOR, OWNER = "editor", "owner"
PEOPLE = (GUEST, GUEST_LINK, STRANGER, STRANGER_LINK, COLLEAGUE, UNCONFIRMED, EDITOR, OWNER)

INVITED_PEOPLE = {EDITOR, OWNER}
LINK_PEOPLE = {GUEST_LINK, STRANGER_LINK}
SIGNED_IN = {STRANGER, STRANGER_LINK, COLLEAGUE, UNCONFIRMED, EDITOR, OWNER}

VIEW = ("shell", "frame", "thumbnail", "map", "map files")
COMMENT = ("comments", "post")
TAKE = ("files", "source", "export")

#: Level -> (who can open it, who can read its files). Commenting and forking need a session too.
TABLE = {
	access.INVITED: (INVITED_PEOPLE, INVITED_PEOPLE),
	access.DOMAIN: (INVITED_PEOPLE | {COLLEAGUE}, INVITED_PEOPLE | {COLLEAGUE}),
	access.LINK: (INVITED_PEOPLE | LINK_PEOPLE, INVITED_PEOPLE),
	access.PUBLIC: (set(PEOPLE), set(PEOPLE)),
}


class TestLevels(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		utils.require_webserver()
		cls.users = {
			OWNER: utils.make_user("lv-owner", "d2tlvowner"),
			EDITOR: utils.make_user("lv-editor", "d2tlveditor"),
			COLLEAGUE: utils.make_user("lv-colleague", "d2tlvcolleague"),
			UNCONFIRMED: utils.make_user("lv-unconfirmed", "d2tlvunconfirmed"),
			STRANGER: utils.make_user("lv-stranger", "d2tlvstranger"),
		}
		cls.users[STRANGER_LINK] = cls.users[STRANGER]
		for user in set(cls.users.values()):
			cls.addClassCleanup(utils.drop_user, user)

		for who in (OWNER, COLLEAGUE):
			organisation.confirm(cls.users[who], cls.users[who], organisation.CODE)
		cls.doc = utils.make_prototype(
			cls.users[OWNER],
			SLUG,
			files={"src/App.vue": "<template><p>lv</p></template>\n"},
			title="d2t levels",
		)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		cls.addClassCleanup(thumbnails.forget, cls.doc.name)
		thumbnails.store(cls.doc.name, [{"theme": "light", "route": "/", "png_base64": PIXEL_B64}], "1")
		with set_user(cls.users[OWNER]):
			sharing.invite(cls.doc, "d2tlveditor")
		cls.headers = {
			who: utils.api_auth_header(user) for who, user in cls.users.items() if who != STRANGER_LINK
		}
		cls.headers[STRANGER_LINK] = cls.headers[STRANGER]

	def set_level(self, level: str) -> None:
		doc = frappe.get_doc("Sketch Prototype", self.doc.name)
		access.set_level(doc, level)
		frappe.db.commit()
		self.doc = doc
		# Opening a Prototype up drops its recording, so every level has one of its own.
		self.recording = maps.store(doc.name, recorded(), maps.revision(doc.name))
		self.link = {}
		if doc.link_key:
			opened = utils.request("GET", f"{PATH}?key={doc.link_key}")
			self.link = opened.cookies.get_dict()

	def ask(self, who: str, method: str, path: str, **kwargs) -> int:
		cookies = {name: value for name, value in self.link.items() if name.startswith("sketch_link_")}
		if who in LINK_PEOPLE:
			kwargs["cookies"] = cookies
		return utils.request(method, path, headers=self.headers.get(who), **kwargs)

	def open_doors(self, who: str) -> set[str]:
		"""Every door that let this person in."""
		name, slug = self.doc.name, f"slug={SLUG}&username=d2tlvowner"
		method = "/api/method/sketch."
		doors = {
			"shell": ("GET", PATH, {}),
			"frame": ("GET", f"{PATH}?frame=1", {}),
			"thumbnail": ("GET", f"/t/d2tlvowner/{SLUG}/light.png", {}),
			"map": ("GET", f"{PATH}?map=1", {}),
			"map files": ("GET", f"/m/d2tlvowner/{SLUG}/{self.recording}/map.json", {}),
			"files": ("GET", f"{method}api.list_prototype_files?{slug}", {}),
			"source": ("GET", f"{method}api.read_prototype_file?{slug}&path=src/App.vue", {}),
			"export": ("GET", f"{method}api.export_prototype?{slug}", {}),
			"comments": ("POST", f"{method}viewer_api.comments_list", {"name": name}),
			"post": (
				"POST",
				f"{method}viewer_api.comment_add",
				{"name": name, "text": "hello", "anchor": json.dumps(ANCHOR)},
			),
			"fork": ("POST", f"{method}api.fork_prototype", {"username": "d2tlvowner", "slug": SLUG}),
			"like": ("POST", f"{method}api.like", {"prototype": name}),
		}
		opened, refused = set(), {}
		for door, (verb, path, data) in doors.items():
			answer = self.ask(who, verb, path, data=data or None)
			if answer.status_code == 200:
				opened.add(door)
			else:
				refused[door] = answer.status_code

		for door, status in refused.items():
			# A person who commented before is told it was made private. Nobody else learns it exists.
			if door in ("shell", "map"):
				expected = {403, 404} if who in SIGNED_IN else {404}
			else:
				expected = {403, 404} if door in (*COMMENT, "fork", "like") else {404}
			self.assertIn(status, expected, f"{who} at {door}")
		return opened

	def test_every_person_at_every_door(self):
		for level, (viewers, takers) in TABLE.items():
			frappe.db.delete("Sketch Comment", {"prototype": self.doc.name})
			self.set_level(level)
			for who in PEOPLE:
				expected = set()
				if who in viewers:
					expected.update(VIEW)
					expected.update(COMMENT if who in SIGNED_IN else ())
				if who in takers:
					expected.update(TAKE)
					expected.update({"fork"} if who in SIGNED_IN else ())
				if level == access.PUBLIC and who in SIGNED_IN - {OWNER}:
					expected.add("like")
				with self.subTest(level=level, who=who):
					self.assertEqual(self.open_doors(who), expected)

	def test_only_public_is_listed(self):
		for level in access.LEVELS:
			self.set_level(level)
			public = level == access.PUBLIC
			with self.subTest(level=level):
				for sort in ("newest", "popular"):
					rows = api.public_prototypes(search="d2t levels", sort=sort)["items"]
					self.assertEqual([row["name"] for row in rows], [self.doc.name] if public else [])
				self.assertEqual("d2tlvowner" in {row["username"] for row in api.public_owners()}, public)
				profile = utils.request("GET", "/u/d2tlvowner")
				self.assertEqual(profile.status_code, 302 if public else 404)
				robots = utils.request("GET", PATH, headers=self.headers[OWNER]).headers.get("X-Robots-Tag")
				self.assertEqual(robots, None if public else "noindex")

	def test_the_organisation_tab_lists_the_domain_level_for_its_own_people_only(self):
		for level in access.LEVELS:
			self.set_level(level)
			for who in (OWNER, COLLEAGUE, UNCONFIRMED, STRANGER, EDITOR):
				with self.subTest(level=level, who=who), set_user(self.users[who]):
					found = api.organisation_prototypes(search="d2t levels")
					listed = level == access.DOMAIN and who in (OWNER, COLLEAGUE)
					self.assertEqual(
						[row["name"] for row in found["items"]], [self.doc.name] if listed else []
					)

	def test_the_organisation_filters_narrow_the_list_and_reach_nothing_else(self):
		owner = frappe.db.get_value("User", self.users[OWNER], "username")
		self.set_level(access.DOMAIN)
		with set_user(self.users[COLLEAGUE]):

			def names(**filters):
				found = api.organisation_prototypes(search="d2t levels", **filters)["items"]
				return [row["name"] for row in found]

			self.assertEqual(names(owner=owner, kind="prototypes"), [self.doc.name])
			self.assertEqual(names(owner=owner, kind="pages"), [])
			self.assertEqual(names(owner="d2t-nobody"), [])
			mine = {one["username"]: one for one in api.organisation_prototypes()["owners"]}[owner]
			self.assertEqual((mine["count"], mine["pages"]), (1, 0))
			with self.assertRaises(frappe.ValidationError):
				api.organisation_prototypes(kind="secret")
		with set_user(self.users[STRANGER]):
			self.assertEqual(names(owner=owner), [])
			self.assertNotIn(owner, [one["username"] for one in api.organisation_prototypes()["owners"]])
		self.set_level(access.INVITED)
		with set_user(self.users[COLLEAGUE]):
			self.assertEqual(names(owner=owner), [])
			self.assertNotIn(owner, [one["username"] for one in api.organisation_prototypes()["owners"]])

	def test_an_agent_lists_only_its_own_and_invited_prototypes_at_every_level(self):
		for level in access.LEVELS:
			self.set_level(level)
			for who in (OWNER, EDITOR, COLLEAGUE, STRANGER):
				with self.subTest(level=level, who=who), set_user(self.users[who]):
					rows = tools.call_tool("list_prototypes", {})["structuredContent"]["prototypes"]
					rows = [row for row in rows if row["id"] == self.doc.name]
					self.assertEqual(len(rows), 1 if who in (OWNER, EDITOR) else 0)
					if rows:
						self.assertEqual(
							(rows[0]["access"], rows[0]["is_public"]), (level, level == access.PUBLIC)
						)
						self.assertEqual("?key=" in rows[0]["url"], level == access.LINK)

	def test_an_editor_stays_an_editor_and_nobody_else_becomes_one(self):
		for level in access.LEVELS:
			self.set_level(level)
			for who, role in (
				(EDITOR, "editor"),
				(COLLEAGUE, "viewer"),
				(STRANGER, "viewer"),
				(OWNER, "owner"),
			):
				with self.subTest(level=level, who=who):
					self.assertEqual(sharing.role_of(self.doc.name, self.users[who]), role)

	def test_the_link_preview_shows_the_title_and_no_secret(self):
		self.set_level(access.LINK)
		answer = utils.request("GET", f"{PATH}?key={self.doc.link_key}")
		self.assertIn("d2t levels", answer.text)
		head = answer.text.split("</head>")[0]
		self.assertNotIn(self.doc.link_key, re.sub(r"<script.*?</script>", "", head, flags=re.DOTALL))
		self.assertEqual(answer.headers["Referrer-Policy"], "strict-origin")

	def test_a_link_visitor_gets_only_the_files_the_page_is_drawn_from(self):
		drawn = {
			"src/App.vue": "<script setup>\nimport { a } from './data'\n</script>\n"
			'<template><img src="./assets/logo.js" srcset="./assets/small.js 1x, ./assets/big.js 2x" />'
			'<img src="./assets/my logo (1).js" /><use href="./icons.svg#home" /><img src="./my%20map.svg" /></template>\n',
			"src/router.ts": "import Home from \"./pages/Home.vue\"\nexport default [Home, () => import('../src/late')]\n",
			"src/pages/Home.vue": "<!-- see ../../README.md, once import '../old' -->\n"
			"<script setup>\n// import { secret } from '../old'\n/* import '../older' */\n"
			"import '../app.css'\nimport b from '../b (1).ts'\n</script>\n"
			"<template><p>home, from https://a.example</p></template>\n",
			"src/b (1).ts": "export default 1\n",
			"src/app.css": "p { color: blue }\n",
			"src/pages/Unlinked.vue": "<style>p { color: red }</style>\n",
			"src/data/index.ts": "export * from './deep.js'\n",
			"src/data/deep.js": "export const a = 1\n",
			"src/assets/logo.js": "export default 'x'\n",
			"src/assets/my logo (1).js": "export default 'x'\n",
			"src/assets/small.js": "export default 'x'\n",
			"src/assets/big.js": "export default 'x'\n",
			"src/late.ts": "export default 1\n",
		}
		kept_back = {
			"README.md": "Read [the plan](./notes/plan.md) first\n",
			"src/old.ts": "import './older'\nexport const secret = 1\n",
			"src/older.ts": "export {}\n",
			"notes/plan.md": "a private word\n",
			"src/icons.svg": "<svg></svg>\n",
			"src/my map.svg": "<svg></svg>\n",
			"src/unnamed.ts": "export {}\n",
		}
		# Named and not loaded: `boot.js` needs the file to be there, so it comes empty.
		empty = dict.fromkeys(
			("README.md", "src/old.ts", "src/older.ts", "src/icons.svg", "src/my map.svg"), ""
		)
		cut, whole = {**drawn, **empty}, {**drawn, **kept_back}
		prototype_files.write_files(
			self.doc.name, [{"path": p, "content": c} for p, c in {**drawn, **kept_back}.items()]
		)
		self.addCleanup(lambda: [prototype_files.delete_file(self.doc.name, path) for path in kept_back])

		self.set_level(access.LINK)
		stale, live = (signature.mint(self.doc.name, ttl_seconds=ttl) for ttl in (-60, 600))
		unproved = (
			"frame=1",
			"sig=x",
			"sig=x&exp=9999999999",
			"frame=1&sig=x",
			f"exp={stale['exp']}&sig={stale['sig']}",
		)
		for who, expected in (
			(GUEST_LINK, cut),
			(STRANGER_LINK, cut),
			(EDITOR, whole),
		):
			for query in unproved:
				with self.subTest(who=who, query=query):
					self.assertEqual(self.files_at(who, query), expected)
		with self.subTest("a signature that verifies is the checker's, which draws the whole tree"):
			signed = f"exp={live['exp']}&sig={live['sig']}"
			self.assertEqual(self.files_at(GUEST_LINK, signed), whole)

	def files_at(self, who: str, query: str) -> dict[str, str]:
		"""The files in the Prototype's own document, as this person's browser gets it."""
		cookies = self.link if who in LINK_PEOPLE else {}
		page = utils.request("GET", f"{PATH}?{query}", headers=self.headers.get(who), cookies=cookies)
		return utils.data_slot(page.text)["files"]

	def test_a_file_made_to_be_slow_to_read_is_not(self):
		"""A visit reads every file, so one crafted for the search must not hold a worker."""
		for text in ("<!--", "/*\n", "//\n", "from '", "'.#", "./", "-./", " "):
			with self.subTest(text):
				started = time.monotonic()
				drawn_files.only({"src/App.vue": "from" + text * (1_000_000 // len(text))})
				self.assertLess(time.monotonic() - started, 5)
