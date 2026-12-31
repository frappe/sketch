# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The page_renderer for the files of a map, on /m/<username>/<slug>/.

    state.json               what `maps.state` says now, never cached. A page that waits for a recording reads it
    <stamp>/map.json         the screens, flows, options and states of one recording
    <stamp>/elements.gz      what is on each picture: its elements and their boxes, for the pins
    <stamp>/<n>-<x>.webp     one picture of it: a page, small (s) or large (l), or an option's part (p)
    <stamp>/<n>-c.br         the stills of some of its pages, for the ones looked at closely

The one door to `sketch/maps.py`'s private files, with the thumbnail's access
rule (`sketch/thumbnail.py`): the map of a Prototype is for whoever may open
the Prototype. A URL carries the recording's stamp, so its bytes never change,
and the cache rules are the thumbnail's for the thumbnail's reasons. Only a
`map.json` that names somebody is held against the accounts there are now, each
time (`sketch/map_people.py`), so nobody may keep it.

What a flow says of itself (its goal, its role, a step's note) is drawn on the
Canvas, so somebody in through a link reads it there, though they are not sent
the file it is written in (`sketch/drawn_files.py`).
"""

import json
import os

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer

from sketch import access, map_people, maps, prototype, sharing
from sketch.thumbnail import IMMUTABLE, PUBLIC_MAX_AGE

STATE = "state.json"

#: A bundle has a Prototype's markup in it, so it is text here and never a page.
KINDS = {
	".webp": "image/webp",
	".json": "application/json; charset=utf-8",
	".gz": "application/json; charset=utf-8",
	".br": "text/plain; charset=utf-8",
}


class SketchMapRenderer(BaseRenderer):
	"""Serves one file of one Prototype's map."""

	def __init__(self, path=None, http_status_code=None):
		super().__init__(path=path, http_status_code=http_status_code)
		self.doc = None
		self.file = ""

	def can_render(self) -> bool:
		"""True only when this path is a file of a map the caller may see."""
		if self.path.startswith("m/"):
			# A guest's 404 must not prevent the owner or an editor from loading this file.
			frappe.local.no_cache = True

		parts = self.path.split("/")
		if len(parts) not in (4, 5) or parts[0] != "m" or not parts[1] or not parts[2]:
			return False
		if len(parts) == 4 and parts[3] != STATE:
			return False

		self.doc = prototype.resolve_public(parts[1], parts[2])
		if not self.doc or self.doc.is_page or not sharing.can_view(self.doc.name, frappe.session.user):
			return False

		if len(parts) == 5:
			self.file = maps.file_path(self.doc.name, parts[3], parts[4]) or ""
			return bool(self.file)
		return True

	def render(self):
		"""The file, or a 404 with nothing in it: the callers are `fetch` and `<img>`."""
		if not self.file:
			body = json.dumps(maps.opened(self.doc.name, may_refresh=may_refresh(self.doc.name)))
			return self.build_response(
				body, 200, self.headers_for("application/json; charset=utf-8", "no-store")
			)

		try:
			with open(self.file, "rb") as handle:
				data = handle.read()
		except OSError:
			return self.build_response(b"", 404, {"Cache-Control": "no-store"})

		if os.path.basename(self.file) == maps.MAP:
			recording = json.loads(data)
			if map_people.names(recording):
				stamp = os.path.basename(os.path.dirname(self.file))
				body = json.dumps(map_people.current(recording, stamp), ensure_ascii=False)
				return self.build_response(body, 200, self.headers_for(KINDS[".json"], "no-store"))

		cache = f"public, {PUBLIC_MAX_AGE}" if self.doc.access == access.PUBLIC else f"private, {IMMUTABLE}"
		headers = self.headers_for(KINDS[os.path.splitext(self.file)[1]], cache)
		if self.file.endswith(".gz"):
			headers["Content-Encoding"] = "gzip"
		elif self.file.endswith(".br"):
			headers |= {"Content-Encoding": "br", "Content-Security-Policy": "sandbox; default-src 'none'"}
		return self.build_response(data, 200, headers)

	def headers_for(self, kind: str, cache: str) -> dict:
		return {
			"Content-Type": kind,
			"Cache-Control": cache,
			"X-Content-Type-Options": "nosniff",
			**prototype.robots(self.doc),
		}


def may_refresh(name: str) -> bool:
	"""Whether this reader's visit may ask for a new recording of a map that is out of date (`maps.opened`)."""
	return sharing.role_of(name, frappe.session.user) in ("owner", "editor")


def base(username: str, slug: str) -> str:
	"""The path every file of this Prototype's map is under, with a trailing slash."""
	return f"/m/{username}/{slug}/"
