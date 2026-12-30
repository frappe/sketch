# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Reading tags out of a Vue file: what counts as markup, and what only looks like it.

`sketch.vue_tags` runs on every write an agent makes, on text the agent sent. A
tag it invents becomes a wrong message, and a slow pattern holds a web worker,
so both are pinned here.
"""

import time

from frappe.tests import UnitTestCase

from sketch.vue_tags import VueFile, imports

#: As long as a file can get before it is a problem of its own.
ONE_MB = 1_000_000

#: Far above what any of these take (half a second at most on a laptop), far
#: below what one that goes back over the text would take (minutes).
SECONDS = 5


def tags(template: str, *wanted: str) -> list[tuple[str, list[str]]]:
	file = VueFile(f"<template>{template}</template>")
	return [(tag.name, [name for name, _ in tag.attributes]) for tag in file.tags(set(wanted or ("A",)))]


class TestVueTags(UnitTestCase):
	def test_values_can_hold_anything_but_their_own_quote(self):
		self.assertEqual(
			tags("""<A :x="a > b" y='"/>' :z="`${c ? '<A>' : 1}`" @w="() => { d = '}}' }"\n\t:last="1" />"""),
			[("A", [":x", "y", ":z", "@w", ":last"])],
		)

	def test_attributes_without_quotes_or_a_value(self):
		self.assertEqual(
			tags("<A one two=3 four = '5' v-model:open.lazy='x'/>"),
			[("A", ["one", "two", "four", "v-model:open.lazy"])],
		)

	def test_case_tells_a_component_from_an_element(self):
		self.assertEqual(tags("<a x /><A y />"), [("A", ["y"])])

	def test_what_only_looks_like_a_tag(self):
		for text in (
			"<!-- <A x /> -->",
			"{{ '<A x />' }}",
			"<textarea><A x /></textarea>",
			"a < A",
			"</A>",
		):
			with self.subTest(text):
				self.assertEqual(tags(f"<div>{text}</div><A real />"), [("A", ["real"])])

	def test_only_the_template_is_read(self):
		file = VueFile(
			"<script setup>\nconst a = '<A script />'\n</script>\n"
			"<docs><A docs /></docs>\n"
			"<template><B><template #x><A real /></template></B></template>\n"
			"<style>/* <A style /> */</style>\n"
		)
		self.assertEqual([tag.attributes[0].name for tag in file.tags({"A"})], ["real"])

	def test_a_template_vue_does_not_read_as_markup_gives_nothing(self):
		self.assertEqual(list(VueFile('<template lang="pug">\nA(x) <A x />\n</template>').tags({"A"})), [])
		self.assertEqual(tags("<div v-pre><A x /></div>"), [])

	def test_a_broken_file_gives_no_more_than_it_holds(self):
		for source in (
			"",
			"<",
			"<template",
			"<template>",
			"<template><A x",
			'<template><A x="',
			"<template><!--",
		):
			with self.subTest(source):
				list(VueFile(source).tags({"A"}))

	def test_imports_by_name(self):
		self.assertEqual(
			imports(
				"import Vue, { ref as r } from 'vue'\n"
				'import {\n\tButton, // the button\n\tDropdown as Menu,\n\ttype Size,\n} from "frappe-ui"\n'
				"import { List } from 'frappe-ui/list'\n"
				"import type { Props } from 'frappe-ui'\n"
				"import * as all from 'frappe-ui'\n"
				"import './style.css'\n"
				"// import { Dialog } from 'frappe-ui'\n"
				"const text = \"import { Popover } from 'frappe-ui'\"\n"
				"const more = `import { Badge } from 'frappe-ui'`\n"
			),
			{
				"r": ("vue", "ref"),
				"Button": ("frappe-ui", "Button"),
				"Menu": ("frappe-ui", "Dropdown"),
				"List": ("frappe-ui/list", "List"),
			},
		)

	def test_hostile_text_takes_time_in_step_with_its_length(self):
		for name, before, unit in (
			("open tags", "<template>", "<"),
			("tags in tags", "<template>", "<A "),
			("open quotes", "<template><A ", 'a="'),
			("spaces", "<template><A a", " "),
			("bare names", "<template><A ", "a "),
			("comments", "<template>", "<!--"),
			("mustaches", "<template>", "{{"),
			("templates", "", "<template>"),
			("blocks", "", "<b></b>"),
			("quotes in a script", "<script>", "'"),
			("backslashes in a script", "<script>'", "\\"),
			("escaped backticks", "<script>`", "\\`"),
			("open comments", "<script>", "/*"),
			("imports without an end", "<script>", "import {a from 'b'\n"),
		):
			with self.subTest(name):
				source = before + unit * (ONE_MB // len(unit)) + "</script></template>"
				started = time.monotonic()
				list(VueFile(source).tags({"A"}))
				self.assertLess(time.monotonic() - started, SECONDS)
