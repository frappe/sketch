# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A Page: one thing somebody reads (a report, a plan, a review), made in one call.

There is no Page doctype. What `create` leaves is an ordinary private Prototype
with one route, so sharing, comments, versions and every other tool work on it,
and it can grow more pages. `is_page` is set on it for one reason: My prototypes
shows Pages and Prototypes in tabs of their own. The parts a Page is built
from are the Runtime's (`sketch:page`, runtime/page/), so its files hold only
what is its own.
"""

from dataclasses import dataclass

import frappe

from sketch import checkd, pictures, prototype, prototype_files, versions

#: The file the agent's page goes in.
PAGE = "src/pages/Page.vue"

#: The two files the Runtime mounts a Prototype by. An agent never writes them.
SETUP = {
	"src/App.vue": """<script setup>
import { RouterView } from 'vue-router'
</script>

<template>
  <RouterView />
</template>
""",
	"src/router.ts": "import Page from './pages/Page.vue'\n\nexport default [{ path: '/', component: Page }]\n",
}

#: What a new Page is looked at in: a laptop, then a phone.
VIEWPORTS = ({"width": 1280, "height": 800}, {"width": 390, "height": 844})


def create(
	title: str, vue: str, files: list[dict], taken: list[dict] | None = None
) -> "frappe.model.document.Document":
	"""A new private Prototype holding `vue` as its one page, with its changes pending.

	`taken` is the pictures its agent sent before: `{name, id}`, each one module in src/assets/.
	"""
	doc = prototype.create(title, is_page=True)
	for picture in taken or []:
		path = f"src/assets/{picture['name'].strip()}.js"
		files = [*files, {"path": path, "content": pictures.take(picture["id"])}]
	refuse_own_paths(doc.name, files)
	refuse_twice(doc.name, files)
	own = [{"path": path, "content": content} for path, content in {**SETUP, PAGE: vue}.items()]
	written = prototype_files.write_files(doc.name, [*own, *files])
	versions.note_write(doc.name, written, set())
	return doc


def refuse_own_paths(name: str, files: list[dict]) -> None:
	"""`files` must not replace a file `create` writes: the page would lose its mount without a word.

	Two spellings are one file when `safe_join`, which places every write, puts them in one place.
	"""
	own = {prototype_files.safe_join(name, path): path for path in (*SETUP, PAGE)}
	for entry in files:
		path = own.get(prototype_files.safe_join(name, entry["path"]))
		if path == PAGE:
			frappe.throw(frappe._("files must not hold {0}: pass the page as `vue`.").format(PAGE))
		if path:
			frappe.throw(frappe._("files must not hold {0}: Sketch writes it for a page.").format(path))


def refuse_twice(name: str, files: list[dict]) -> None:
	"""Two pictures of one name, or a picture and a file, would leave only the last, and nothing would say so."""
	seen = set()
	for entry in files:
		place = prototype_files.safe_join(name, entry["path"])
		if place in seen:
			frappe.throw(
				frappe._("{0} is there twice. Give each picture and file its own name.").format(entry["path"])
			)
		seen.add(place)


@dataclass
class Look:
	"""What came of opening a page at each of VIEWPORTS, in order."""

	#: One report per width that was opened. Only the last one can hold an error.
	reports: list[dict]

	#: Why the service gave no answer for the next width. "" when it answered every time it was asked.
	reason: str = ""

	@property
	def broken(self) -> bool:
		return bool(self.reports) and self.reports[-1].get("status") != "ok"

	@property
	def report(self) -> dict | None:
		"""The one to answer with: the one that holds the error, else the first."""
		if not self.reports:
			return None
		return self.reports[-1 if self.broken else 0]

	@property
	def missed(self) -> tuple[dict, ...]:
		"""The sizes nobody has seen the page at, because the service gave no answer."""
		return VIEWPORTS[len(self.reports) :] if self.reason else ()


def look(doc) -> Look:
	"""Open the page in the check service at each of VIEWPORTS, up to the first that shows an error.

	A width the service gives no answer for ends the look too. That is no
	verdict on the page: the service was busy or down, or the check ran out of
	time, which a slow server and a page that hangs the browser both do.
	"""
	reports = []
	for viewport in VIEWPORTS:
		try:
			checkd.claim_slot()
			report = checkd.run(doc, screenshot=True, viewport=viewport, full_page=True)
		except checkd.Unavailable as e:
			return Look(reports, str(e))
		if checkd.fault(report):
			return Look(reports, checkd.fault(report))
		# The walk gives up on a page that hangs while it draws, and says so here: nobody saw it.
		if report.get("status") == "ok" and not report.get("visited") and report.get("skipped"):
			return Look(reports, report["skipped"][0]["reason"])
		reports.append(report)
		if report.get("status") != "ok":
			break

	return Look(reports)
