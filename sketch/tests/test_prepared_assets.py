# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A prepared page's stand-in answers to every name the Runtime asks for.

`sketch:compiler` and `sketch:tailwind` name one other file on a prepared page
(`runtime/prepared/page.js`). An import of a name it lacks fails before
anything runs: every prepared page would be blank, and today's would be fine.
"""

import os
import re

import frappe
from frappe.tests import IntegrationTestCase

IMPORT = re.compile(r"import\s+(?:\{([^}]*)\}|\*\s+as\s+(\w+))\s+from\s+['\"]sketch:(compiler|tailwind)['\"]")
EXPORT = re.compile(r"^export (?:async function|function|const) (\w+)", re.MULTILINE)

#: The recorder runs in a page of its own, on the real two.
SKIP = {"prepared", "node_modules", "versions"}


def runtime_dir() -> str:
	return os.path.join(frappe.get_app_path("sketch"), "..", "runtime")


def asked_for(text: str) -> set[tuple[str, str]]:
	"""(file, name) for each name this source takes from the compiler or the styles engine."""
	found = set()
	for names, namespace, file in IMPORT.findall(text):
		if namespace:
			taken = re.findall(rf"\b{namespace}\.(\w+)", text)
		else:
			taken = [name.split(" as ")[0].strip() for name in names.split(",") if name.strip()]
		found |= {(file, name) for name in taken}
	return found


class TestPreparedAssets(IntegrationTestCase):
	def test_the_stand_in_has_every_name_the_runtime_asks_for(self):
		asked = set()
		for base, folders, files in os.walk(runtime_dir()):
			folders[:] = [folder for folder in folders if folder not in SKIP]
			for file in files:
				if file.endswith((".js", ".ts", ".vue")):
					with open(os.path.join(base, file), encoding="utf-8") as handle:
						asked |= asked_for(handle.read())

		self.assertIn(("compiler", "toCJS"), asked, "boot.js was not read, so this checks nothing")
		self.assertIn("tailwind", {file for file, _ in asked})
		for file in ("compiler", "tailwind"):
			with open(os.path.join(runtime_dir(), "prepared", f"{file}.js"), encoding="utf-8") as handle:
				has = set(EXPORT.findall(handle.read()))
			self.assertEqual({name for where, name in asked if where == file} - has, set(), file)

	def test_a_namespace_import_counts_each_name_used_on_it(self):
		text = "import * as engine from 'sketch:tailwind'\nengine.start(); engine.seed(x)"
		self.assertEqual(asked_for(text), {("tailwind", "start"), ("tailwind", "seed")})
