# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The fonts a design system can use: sixteen OFL families, listed in fonts.json, served with CORS."""

import os

from frappe.tests import IntegrationTestCase

from sketch import fonts
from sketch.tests import utils

#: How many families of each kind `fonts.json` lists.
FONT_CATEGORIES = {"sans": 6, "serif": 4, "mono": 3, "display": 3}


class TestFonts(IntegrationTestCase):
	def test_the_manifest_lists_sixteen_families_with_their_files(self):
		families = fonts.manifest()["families"]
		self.assertEqual(len(families), 16)
		self.assertIn("Inter", [f["family"] for f in families])
		for category, count in FONT_CATEGORIES.items():
			self.assertEqual(sum(f["category"] == category for f in families), count, category)

		total = 0
		for family in families:
			low, high = family["weights"]
			self.assertLess(low, high, family["family"])
			self.assertEqual(family["licence"], "OFL-1.1")
			self.assertEqual(bool(family["italic"]), "italic" in family["files"], family["family"])
			for url in family["files"].values():
				prefix, slug, filename = url.strip("/").split("/")
				self.assertEqual((prefix, slug), (fonts.PREFIX, family["slug"]))
				path = fonts.font_path(slug, filename)
				self.assertTrue(path, url)
				total += os.path.getsize(path)
			with open(fonts.font_path(family["slug"], "OFL.txt")) as handle:
				self.assertIn("SIL Open Font License", handle.read())
		self.assertLess(total, 4 * 1024 * 1024)

	def test_a_font_is_served_with_cors(self):
		renderer = fonts.SketchFontRenderer(path="sketch-fonts/inter/normal.woff2")
		self.assertTrue(renderer.can_render())
		response = renderer.render()
		self.assertEqual(response.headers["Access-Control-Allow-Origin"], "*")
		self.assertEqual(response.headers["Content-Type"], "font/woff2")
		self.assertTrue(response.get_data().startswith(b"wOF2"))

	def test_nothing_else_is_served(self):
		for path in (
			"sketch-fonts/inter/../fonts.json",
			"sketch-fonts/../runtimes/x.js",
			"sketch-fonts/inter/missing.woff2",
			"sketch-fonts/fonts.json",
			"sketch-fonts/inter/.hidden.woff2",
		):
			self.assertFalse(fonts.SketchFontRenderer(path=path).can_render(), path)

	def test_the_site_serves_it_to_an_opaque_origin(self):
		utils.require_webserver()
		response = utils.request("GET", "/sketch-fonts/geist-mono/normal.woff2", headers={"Origin": "null"})
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.headers["Access-Control-Allow-Origin"], "*")
		self.assertEqual(response.headers["Content-Type"], "font/woff2")
