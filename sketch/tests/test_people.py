# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""`sketch:people`: faces and company logos that ship with the Runtime.

Agents draw people as `<Avatar :label="name" />`, so every prototype showed grey initials. `photo(name)` and
`logo(company)` (runtime/people/index.ts) give each a picture. A name keeps its picture for the page load, and two
names on one page do not share one while a free one is left. The pictures sit beside people.js in the Runtime folder, so a check, a thumbnail and a
Guest all draw them without a request off the site.

`people_module.mjs` runs the built module in node; `people_frame.mjs` opens a Prototype that uses it in Chromium.
Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import os
import re
import unittest
from urllib.parse import urlparse

import frappe
from frappe.tests import IntegrationTestCase

from sketch import runtime_assets
from sketch.tests import utils

FACES = 18
COMPANIES = 20
WOMEN = {"Elena Rossi", "Amara Okafor", "Sofia Marin", "Mei Lin", "Hana Sato", "Clara Hughes", "Priya Nair"}

TREE = {
	"src/App.vue": "<template>\n  <RouterView />\n</template>\n",
	"src/pages/Home.vue": (
		"<script setup>\nimport { Avatar } from 'frappe-ui'\nimport { logo, photo } from 'sketch:people'\n"
		"const team = ['Maya Chen', 'John Smith', 'Maya Chen']\n</script>\n\n"
		"<template>\n  <div class='flex gap-2 p-4'>\n"
		"    <Avatar v-for='(name, i) in team' :key='i' :label='name' :image='photo(name)' size='2xl' />\n"
		"    <Avatar label='Acme Corp' :image=\"logo('Acme Corp')\" shape='square' size='2xl' />\n"
		"  </div>\n</template>\n"
	),
	"src/router.ts": (
		"import Home from './pages/Home.vue'\n\nexport default [{ path: '/', component: Home }]\n"
	),
}


def file_of(url: str) -> str:
	return os.path.basename(urlparse(url).path)


class TestPeopleModule(IntegrationTestCase):
	"""What photo() and logo() answer, from the built people.js."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.folder = frappe.get_app_path("sketch", "public", "runtimes", utils.newest_runtime())
		recipe = json.dumps(tasks_recipe_people())
		run = utils.run_node("people_module.mjs", os.path.join(cls.folder, "people.js"), recipe, timeout=60)
		if run.returncode:
			raise AssertionError(f"people_module.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)
		cls.women = {p["photo"] for p in cls.answer["people"] if p["name"] in WOMEN}

	def test_the_lists_hold_every_face_and_logo_once(self):
		people, companies = self.answer["people"], self.answer["companies"]
		self.assertEqual(len(people), FACES)
		self.assertEqual(len(companies), COMPANIES)
		self.assertEqual(len({p["photo"] for p in people}), FACES)
		self.assertEqual(len({c["logo"] for c in companies}), COMPANIES)

	def test_every_url_names_a_file_in_the_runtime(self):
		urls = [p["photo"] for p in self.answer["people"]] + [c["logo"] for c in self.answer["companies"]]
		for url in urls:
			with self.subTest(url=url):
				self.assertTrue(os.path.isfile(os.path.join(self.folder, file_of(url))), url)

	def test_a_name_keeps_its_picture(self):
		"""Case and spacing do not matter, and a fresh page load meeting the same names gives the same picture."""
		self.assertEqual(len(set(self.answer["maya"])), 1)
		self.assertEqual(len(set(self.answer["acme"])), 1)
		self.assertEqual(self.answer["mayaAgain"], self.answer["maya"][0])
		self.assertTrue(self.answer["maya"][0])

	def test_an_empty_name_gets_no_picture(self):
		"""Avatar then falls back to its initials, which is the "no photo" state."""
		self.assertEqual(self.answer["empty"], ["", "", "", ""])

	def test_a_known_first_name_gets_a_matching_face(self):
		for url in self.answer["feminine"]:
			self.assertIn(url, self.women)
		for url in self.answer["masculine"]:
			self.assertNotIn(url, self.women)

	def test_seeded_names_keep_their_own_picture(self):
		"""Even after other names took pictures first."""
		self.assertEqual(self.answer["roster"], [p["photo"] for p in self.answer["people"]])
		self.assertEqual(self.answer["companyRoster"], [c["logo"] for c in self.answer["companies"]])

	def test_ten_people_and_ten_companies_on_one_page_never_repeat(self):
		self.assertEqual(len(set(self.answer["team"])), 10, self.answer["team"])
		self.assertEqual(len(set(self.answer["firms"])), 10, self.answer["firms"])

	def test_a_namesake_does_not_take_the_seeded_face(self):
		"""Leo Park beside Leo Tan: two men, two faces, and Leo Park keeps his on the way back."""
		park, tan, park_again = self.answer["namesakes"]
		self.assertNotEqual(park, tan)
		self.assertEqual(park, park_again)
		self.assertNotIn(park, self.women)

	def test_a_picture_repeats_only_once_the_pool_is_used_up(self):
		"""Thirty unknown names use all 18 faces first; nine women share the seven women's faces, never a man's."""
		self.assertEqual(len(set(self.answer["crowd"][:FACES])), FACES)
		self.assertTrue(set(self.answer["women"]) <= self.women)
		self.assertEqual(len(set(self.answer["women"][:7])), 7)

	def test_the_tasks_recipe_people_all_look_different(self):
		names = tasks_recipe_people()
		self.assertGreaterEqual(len(names), 6)
		self.assertEqual(
			len(set(self.answer["tasks"])), len(names), dict(zip(names, self.answer["tasks"], strict=True))
		)


def tasks_recipe_people() -> list[str]:
	"""The names in the Tasks recipe's `people` list, as the recipe file writes them."""
	source = open(frappe.get_app_path("sketch", "recipes", "tasks", "src", "lib", "tasks.ts")).read()
	block = source[source.index("export const people = [") :]
	block = block[: block.index("\n]")]
	return re.findall(r"name: '([^']+)'", block)


class TestPeopleServed(IntegrationTestCase):
	"""Every picture is reachable where a sandboxed Prototype asks for it."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.pin = utils.newest_runtime()
		cls.folder = frappe.get_app_path("sketch", "public", "runtimes", cls.pin)

	def test_the_import_map_names_the_module(self):
		manifest = json.loads(open(os.path.join(self.folder, "manifest.json")).read())
		self.assertEqual(manifest["importMap"]["sketch:people"], "people.js")
		html = open(os.path.join(self.folder, "viewer.html")).read()
		# Cached for a year, so a rebuilt file has to be a new URL.
		names = {name: f"sketch:{name}" for name in ("people", "ui", "page", "tailwind")}
		names["frappe-ui-experimental"] = "frappe-ui/experimental"
		for name, specifier in names.items():
			self.assertRegex(html, f'"{specifier}": "/assets/sketch/runtimes/{self.pin}/{name}.js\\?v=[0-9a-f]{{8}}"')

	def test_every_picture_is_served_with_its_type(self):
		utils.require_webserver()
		files = sorted(f for f in os.listdir(self.folder) if f.startswith(("face-", "logo-")))
		self.assertEqual(len(files), FACES + COMPANIES)
		for name in files:
			with self.subTest(file=name):
				response = utils.request("GET", f"/{runtime_assets.PREFIX}/{self.pin}/{name}")
				self.assertEqual(response.status_code, 200)
				kind = "image/png" if name.endswith(".png") else "image/svg+xml"
				self.assertEqual(response.headers.get("Content-Type"), kind)


class TestPeopleInPrototype(IntegrationTestCase):
	"""A Prototype that imports `sketch:people` boots and draws every picture, as a Guest and off no other host."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("people", "d2tpeople")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.doc = utils.make_prototype(cls.owner, "d2t-people", files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		frappe.db.commit()

		path = f"/u/{utils.username_of(cls.owner)}/d2t-people?frame=1"
		args = [
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			path,
		]
		if os.environ.get("SKETCH_SHOTS"):
			args.append(os.path.join(os.environ["SKETCH_SHOTS"], "people-frame.png"))
		run = utils.run_node("people_frame.mjs", *args, timeout=120)
		if run.returncode:
			raise AssertionError(f"people_frame.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)

	def test_it_boots_clean(self):
		self.assertEqual(self.answer["status"], "ok", self.answer)
		self.assertEqual(self.answer["errors"], [])
		self.assertEqual(self.answer["refused"], [])

	def test_every_picture_loads_from_the_pinned_runtime(self):
		images = self.answer["images"]
		self.assertEqual(len(images), 4, images)
		for image in images:
			with self.subTest(alt=image["alt"]):
				self.assertGreater(image["width"], 0, image)
				self.assertTrue(
					urlparse(image["src"]).path.startswith(f"/{runtime_assets.PREFIX}/{self.doc.pin}/"), image
				)

	def test_one_name_is_one_face_on_the_page(self):
		maya = [image["src"] for image in self.answer["images"] if image["alt"] == "Maya Chen"]
		self.assertEqual(len(maya), 2)
		self.assertEqual(maya[0], maya[1])
