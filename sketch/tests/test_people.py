# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""`sketch:people`: faces and company logos that ship with the Runtime.

Agents draw people as `<Avatar :label="name" />`, so every prototype showed grey initials. `photo(name)` and
`logo(company)` (runtime/people/index.ts) give each a picture, and the same name always the same one, so a person
looks alike on every screen. The pictures sit beside people.js in the Runtime folder, so a check, a thumbnail and a
Guest all draw them without a request off the site.

`people_module.mjs` runs the built module in node; `people_frame.mjs` opens a Prototype that uses it in Chromium.
Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import os
import unittest
from urllib.parse import urlparse

import frappe
from frappe.tests import IntegrationTestCase

from sketch import runtime_assets
from sketch.tests import utils

FACES = 18
COMPANIES = 20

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
		run = utils.run_node("people_module.mjs", os.path.join(cls.folder, "people.js"), timeout=60)
		if run.returncode:
			raise AssertionError(f"people_module.mjs failed: {run.stderr[-1500:]}")
		cls.answer = json.loads(run.stdout)
		cls.sex = {person["photo"]: person["name"] for person in cls.answer["people"]}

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

	def test_the_same_name_gets_the_same_picture(self):
		"""Case and spacing do not matter: "Maya" is one person on every screen."""
		self.assertEqual(len(set(self.answer["maya"])), 1)
		self.assertEqual(len(set(self.answer["acme"])), 1)
		self.assertTrue(self.answer["maya"][0])

	def test_an_empty_name_gets_no_picture(self):
		"""Avatar then falls back to its initials, which is the "no photo" state."""
		self.assertEqual(self.answer["empty"], ["", "", "", ""])

	def test_a_known_first_name_gets_a_matching_face(self):
		women = {p["photo"] for p in self.answer["people"][:7]}
		for url in self.answer["feminine"]:
			self.assertIn(url, women)
		for url in self.answer["masculine"]:
			self.assertNotIn(url, women)

	def test_the_seed_lists_agree_with_the_helpers(self):
		"""A person seeded from `people` keeps their own face, and so does anyone with their first name."""
		faces = [p["photo"] for p in self.answer["people"]]
		self.assertEqual(self.answer["roster"], faces)
		self.assertEqual(self.answer["rosterFirstName"], faces)
		self.assertEqual(self.answer["companyRoster"], [c["logo"] for c in self.answer["companies"]])

	def test_other_names_spread_over_the_pictures(self):
		"""Sixty made-up names use most of the faces and logos, not a few."""
		self.assertGreaterEqual(len(set(self.answer["strangerFaces"])), FACES - 3)
		self.assertGreaterEqual(len(set(self.answer["strangerLogos"])), COMPANIES - 4)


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
		self.assertIn(f'"sketch:people": "/assets/sketch/runtimes/{self.pin}/people.js"', html)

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
