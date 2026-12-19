# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The fonts a design system can use, and the page_renderer on /sketch-fonts/<slug>/<file>.

Sixteen OFL families live in `sketch/public/fonts/<slug>/`: the variable
weight axis, latin subset, as `normal.woff2` and, where the family has one,
`italic.woff2`, each folder with its licence (`OFL.txt`). `fonts.json` lists
them (family, slug, category, weights, files, stack) for the picker and the
skill.

A sandboxed Prototype runs in an opaque origin, where a `@font-face` request
is cross-origin and needs `Access-Control-Allow-Origin`, which /assets cannot
send (`sketch.runtime_assets` says why). This route serves the same public
bytes with that header, so the page, its thumbnails and `check` load them.
"""

import json
import os

import frappe

from sketch import runtime_assets

#: The first path segment this renderer answers.
PREFIX = "sketch-fonts"

#: A week, not a year: a font file keeps its URL when the family is updated.
CACHE = "public, max-age=604800"

TYPES = {
	".woff2": "font/woff2",
	".txt": "text/plain; charset=utf-8",
}


def fonts_root() -> str:
	return frappe.get_app_path("sketch", "public", "fonts")


def manifest() -> dict:
	"""`fonts.json`: {"about", "families": [{family, slug, category, weights, italic, files, stack, ...}]}."""
	with open(os.path.join(fonts_root(), "fonts.json")) as handle:
		return json.load(handle)


def font_path(slug: str, filename: str) -> str | None:
	"""Absolute path to one file of one family, or None when it is not one."""
	return runtime_assets.contained(fonts_root(), slug, filename, TYPES)


class SketchFontRenderer(runtime_assets.SketchRuntimeRenderer):
	"""Serves one font file, readable from an opaque origin."""

	prefix = PREFIX
	types = TYPES
	cache = CACHE

	def find(self, folder: str, filename: str) -> str | None:
		return font_path(folder, filename)
