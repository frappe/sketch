# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The reply to a write names the settings frappe-ui ignores.

`<Dropdown placement="bottom-end">` renders, reports nothing, and opens its menu
in the wrong place. The agent is told in the reply to its own write, so the two
ways this can fail are saying nothing and saying something untrue. An untrue
line is the worse one: the agent then breaks a page that worked. Most cases here
are therefore about silence.
"""

import json
import os
import subprocess
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from sketch import events, ignored_settings
from sketch.mcp import tools
from sketch.tests import utils

IMPORTS = """<script setup>
import { Button, Dropdown, Dropdown as Menu, FormControl, SettingsBody, SettingsNavItem, TabButtons } from 'frappe-ui'
import { List, ListRow } from 'frappe-ui/list'
</script>
"""


def app_path(*parts: str) -> str:
	return os.path.join(frappe.get_app_path("sketch"), "..", *parts)


def versions() -> list[str]:
	folder = app_path("runtime", "versions")
	return sorted(
		name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name, "package.json"))
	)


class TestSettingsLists(UnitTestCase):
	"""`sketch/frappe_ui_settings/`, which `runtime/settings-list/make.mjs` writes."""

	def test_every_version_has_a_list(self):
		"""Without one the check is silent for that version, and nobody would notice."""
		self.assertTrue(versions())
		for version in versions():
			with self.subTest(version):
				known = ignored_settings.settings_of(version)
				self.assertIn("frappe-ui", known, f"run: node runtime/settings-list/make.mjs {version}")
				self.assertIn("frappe-ui/list", known)

	def test_a_list_knows_where_leftovers_land(self):
		for version in versions():
			known = ignored_settings.settings_of(version)["frappe-ui"]
			with self.subTest(version):
				# Not declared: its root is a ScrollArea, which takes it.
				self.assertIn("viewportClass", known["SettingsBody"]["passes"])
				# Passed to the control inside.
				self.assertIn("options", known["FormControl"]["passes"])
				# Passed to a Button, which does not take it either.
				self.assertNotIn("placement", known["Dropdown"]["props"] + known["Dropdown"]["passes"])
				self.assertEqual(known["SettingsNavItem"]["required"], ["value"])

	def test_a_list_is_what_the_script_writes(self):
		"""Written by hand, or by an older script, it would drift from frappe-ui."""
		for version in versions():
			with self.subTest(version):
				if not os.path.isdir(app_path("runtime", "versions", version, "node_modules")):
					self.skipTest(f"frappe-ui {version} is not installed: run runtime/build.sh {version}")
				made = os.path.join(frappe.get_site_path("private"), f"d2t-settings-{version}.json")
				self.addCleanup(lambda path=made: os.path.exists(path) and os.remove(path))
				script = app_path("runtime", "settings-list", "make.mjs")
				subprocess.run(
					["node", script, version, os.path.abspath(made)],
					check=True,
					capture_output=True,
					timeout=120,
				)
				with (
					open(made) as new,
					open(app_path("sketch", "frappe_ui_settings", f"{version}.json")) as committed,
				):
					self.assertEqual(new.read(), committed.read())


class TestCheck(UnitTestCase):
	"""One file at a time, against the newest list."""

	def setUp(self):
		self.known = ignored_settings.settings_of(versions()[-1])

	def found(self, template: str, imports: str = IMPORTS) -> list[tuple[str, list[int]]]:
		"""(what is said, lines) for a template that starts on line 1 below the script."""
		source = f"{imports}<template>{template}</template>\n"
		above = imports.count("\n")
		return [
			(("needs " if finding.missing else "") + finding.event, [line - above for line in finding.lines])
			for finding in ignored_settings.check("src/App.vue", source, self.known)
		]

	def report(self, template: str) -> str:
		findings = ignored_settings.check(
			"src/App.vue", f"{IMPORTS}<template>{template}</template>", self.known
		)
		return ignored_settings.report(findings, "1.3.0", self.known)

	# -------------------------------------------------------- what is flagged

	def test_a_setting_nothing_takes(self):
		for markup in (
			'<Dropdown placement="right" />',
			'<Dropdown :placement="side" />',
			'<Dropdown v-bind:placement="side" />',
			'<Dropdown v-bind="more" placement="right" />',
			'<Menu placement="right" />',
			'<Dropdown\n\t:options="a > b ? [] : c"\n\tplacement="right"\n/>',
		):
			with self.subTest(markup):
				self.assertEqual([event for event, _ in self.found(markup)], ["Dropdown.placement"])

	def test_kebab_case_is_the_same_tag_and_the_same_setting(self):
		self.assertEqual(self.found('<list-row :item="x" />'), [("ListRow.item", [1])])
		self.assertEqual(self.found('<List row-key="id" />'), [("List.rowKey", [1])])
		self.assertEqual(self.found('<List :row-height="40" />'), [])
		# One word has no kebab-case: `<menu>` is the element, not the import.
		self.assertEqual(self.found('<menu placement="right" />'), [])

	def test_a_model_the_component_does_not_have(self):
		self.assertEqual(self.found('<Dropdown v-model:open="open" />'), [])
		self.assertEqual(self.found('<Dropdown v-model:shown="open" />'), [("Dropdown.v-model:shown", [1])])
		self.assertEqual(self.found('<Dropdown v-model="open" />'), [("Dropdown.v-model", [1])])

	def test_a_required_setting_that_is_not_there(self):
		self.assertEqual(
			self.found("<SettingsNavItem>One</SettingsNavItem>"), [("needs SettingsNavItem.value", [1])]
		)
		for given in ('value="a"', ':value="a"', 'v-model:value="a"', 'v-bind="item"', ':[name]="a"'):
			with self.subTest(given):
				self.assertEqual(self.found(f"<SettingsNavItem {given}>One</SettingsNavItem>"), [])

	# ---------------------------------------------------------- what is not

	def test_what_a_component_takes_or_passes_on(self):
		for markup in (
			'<Dropdown align="end" side="top" :options="[]" />',
			'<SettingsBody viewport-class="p-4" />',
			'<FormControl type="select" :options="[]" />',
			'<Dropdown class="a" :style="b" key="c" ref="d" :key="e" />',
			'<Dropdown v-if="a" v-for="b in c" v-slot="{ open }" v-tooltip="d" #default />',
			'<Dropdown aria-label="a" :ariaLabel="b" data-x="c" title="d" tabindex="0" id="e" />',
			'<Dropdown @click="a" @select.once="b" v-on:close="c" :onClose="d" />',
			'<Dropdown :[name]="a" v-bind="b" :placement.attr="c" .placement="d" />',
		):
			with self.subTest(markup):
				self.assertEqual(self.found(markup), [])

	def test_markup_that_is_not_markup(self):
		self.assertEqual(
			self.found('<!-- <Dropdown placement="right" /> -->{{ \'<Dropdown placement="x" />\' }}'), []
		)

	def test_a_component_of_the_prototypes_own(self):
		for script in (
			"import Dropdown from './Dropdown.vue'",
			"import { Dropdown } from '../components'",
			"const Dropdown = defineComponent({})",
			"",
		):
			with self.subTest(script):
				self.assertEqual(
					self.found('<Dropdown placement="right" />', f"<script setup>\n{script}\n</script>\n"), []
				)

	def test_an_attribute_the_page_uses(self):
		"""Each of these reached the element and worked, in the real Runtime."""
		buttons = '<Button command="show-modal" commandfor="dialog" />'
		self.assertEqual(self.found(buttons), [])
		files = '<FormControl type="file" capture="environment" webkitdirectory />'
		self.assertEqual(self.found(files), [])

		late = '<Dropdown state="late" />'
		self.assertEqual(self.found(late), [("Dropdown.state", [1])])
		for user in (
			'</template><style scoped>[state="late"] { color: red }</style><template>',
			'<p class="[&_[state=late]]:text-ink-red-4" />',
		):
			with self.subTest(user):
				self.assertEqual(self.found(late + user), [])

	def test_an_open_component_is_never_flagged(self):
		self.known = {"frappe-ui": {"Dropdown": {"props": [], "required": ["options"], "open": True}}}
		self.assertEqual(self.found('<Dropdown placement="right" />'), [])

	# ------------------------------------------------------------- the words

	def test_one_line_for_each_setting_of_a_component(self):
		self.assertEqual(
			self.report(
				'<Dropdown placement="a" />\n<Dropdown placement="b" />\n<SettingsNavItem>x</SettingsNavItem>'
			),
			"frappe-ui 1.3.0 ignores 2 settings here, so they change nothing on the page. Fix them now:\n"
			'src/App.vue:5, 6: Dropdown ignores `placement`. Use `align` ("start", "center" or "end") and `side`.\n'
			"src/App.vue:7: SettingsNavItem needs `value`.",
		)

	def test_the_heading_says_what_is_below_it(self):
		self.assertTrue(
			self.report('<Dropdown placement="a" />').startswith(
				"frappe-ui 1.3.0 ignores 1 setting here, so it changes nothing on the page. Fix it now:\n"
			)
		)
		self.assertEqual(
			self.report("<SettingsNavItem>x</SettingsNavItem>"),
			"frappe-ui 1.3.0 needs 1 setting that is missing here. Add it now:\n"
			"src/App.vue:5: SettingsNavItem needs `value`.",
		)
		self.assertTrue(
			self.report("<SettingsNavItem>x</SettingsNavItem>" * 2).startswith(
				"frappe-ui 1.3.0 needs 2 settings that are missing here. Add them now:\n"
			)
		)

	def test_a_long_report_is_cut(self):
		lines = self.report("".join(f'<Dropdown q{n}="x" />' for n in range(14))).split("\n")
		self.assertEqual(len(lines), 12)
		self.assertEqual(lines[-1], "and 4 more")

		line = self.report('<Dropdown placement="a" />\n' * 8).split("\n")[1]
		self.assertTrue(line.startswith("src/App.vue:5, 6, 7, 8, 9 and 3 more: "), line)

	def test_advice_names_a_setting_that_exists(self):
		self.assertIn("Use `options`.", self.report('<TabButtons :buttons="x" />'))
		self.assertIn("Did you mean `rowHeight`?", self.report('<List row-heigth="4" />'))
		self.assertIn("It takes `active`, `columns`", self.report('<List zebra="4" />'))

		# What to use is there already.
		both = '<TabButtons :options="x" :buttons="x" />'
		self.assertTrue(self.report(both).endswith("TabButtons ignores `buttons`. Remove it."))
		self.assertIn("Use `align`", self.report('<Dropdown align="end" placement="right-end" />'))

		# A version without `options` must not be told to use it.
		self.known = {"frappe-ui": {"TabButtons": {"props": ["items"], "required": [], "passes": []}}}
		self.assertTrue(
			self.report('<TabButtons :buttons="x" />').endswith("ignores `buttons`. It takes `items`.")
		)

	def test_one_mistake_is_one_line(self):
		"""`title` is required, and the line about `label` already asks for it."""
		imports = IMPORTS.replace("SettingsNavItem,", "SettingsNavItem, SettingsRow,")
		self.assertEqual(self.found('<SettingsRow label="Name" />', imports), [("SettingsRow.label", [1])])

	def test_the_written_advice_fits_every_version(self):
		"""Advice for a component a new version dropped is dead text here."""
		for version in versions():
			known = ignored_settings.settings_of(version)
			components = {name: takes for module in known.values() for name, takes in module.items()}
			for (component, setting), (needs, _) in ignored_settings.ADVICE.items():
				with self.subTest(f"{version} {component}.{setting}"):
					takes = components[component]
					self.assertNotIn(setting, takes["props"] + takes["passes"])
					for need in needs:
						name, prop = need.split(".")
						self.assertIn(prop, components[name]["props"])


class TestReply(IntegrationTestCase):
	"""The three tools that write, over real files."""

	BAD = (
		IMPORTS
		+ '<template>\n\t<Dropdown placement="right" />\n\t<Dropdown placement="left" />\n</template>\n'
	)

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.owner = utils.make_user("ignored", "d2tignored")
		cls.addClassCleanup(utils.drop_user, cls.owner)

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.doc = utils.make_prototype(self.owner, "d2t-ignored", files={"src/App.vue": self.BAD})
		self.addCleanup(utils.drop_prototype, self.doc.name)
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(events._buffer().clear)
		events._buffer().clear()
		frappe.set_user(self.owner)
		self.line = (
			f"\nfrappe-ui {self.doc.pin} ignores 2 settings here, so they change nothing on the page. Fix them now:\n"
			'src/App.vue:6, 7: Dropdown ignores `placement`. Use `align` ("start", "center" or "end") and `side`.'
		)

	def call(self, name: str, **arguments) -> str:
		reply = tools.call_tool(name, {"prototype": self.doc.slug, **arguments})
		self.assertFalse(reply["isError"], reply)
		return reply["content"][0]["text"]

	def write(self, content: str | None = None) -> str:
		return self.call("write_files", files=[{"path": "src/App.vue", "content": content or self.BAD}])

	def recorded(self) -> list:
		return [row for row in events._buffer() if row["event"] == events.IGNORED_SETTING]

	def test_every_write_reads_the_finished_file(self):
		self.assertEqual(self.write(), "Wrote 1 file(s): src/App.vue" + self.line)
		# The edit is elsewhere: what is still wrong in the file is still said.
		self.assertEqual(
			self.call(
				"edit_file", path="src/App.vue", old_string="</template>", new_string="<p/></template>"
			),
			"Edited src/App.vue." + self.line,
		)
		edit = {"path": "src/App.vue", "old_string": "<p/>", "new_string": ""}
		self.assertEqual(self.call("edit_files", edits=[edit]), "Edited 1 file(s): src/App.vue" + self.line)

	def test_a_fixed_file_gets_the_reply_it_always_had(self):
		self.write()
		edits = [
			{"path": "src/App.vue", "old_string": f'placement="{side}"', "new_string": f'side="{side}"'}
			for side in ("right", "left")
		]
		self.assertEqual(self.call("edit_files", edits=edits), "Edited 1 file(s): src/App.vue")

	def test_only_vue_files_are_read(self):
		files = [{"path": "src/data.ts", "content": self.BAD}]
		self.assertEqual(self.call("write_files", files=files), "Wrote 1 file(s): src/data.ts")

	def test_one_row_for_each_setting_with_names_only(self):
		content = self.BAD.replace("</template>", "\t<SettingsNavItem>secret</SettingsNavItem>\n</template>")
		files = [{"path": f"src/{name}.vue", "content": content} for name in ("App", "Two")]
		self.call("write_files", files=files)
		self.assertEqual(
			[(row["detail"], row["user"], row["prototype"]) for row in self.recorded()],
			[
				(detail, self.owner, self.doc.name)
				for detail in ("Dropdown.placement", "SettingsNavItem.value")
			],
		)
		self.assertNotIn("secret", json.dumps(self.recorded(), default=str))

	def test_a_hostile_file_cannot_fill_the_event_buffer(self):
		many = "".join(f'<Dropdown q{n}="x" />' for n in range(300))
		self.write(f"{IMPORTS}<template>{many}</template>")
		self.assertEqual(len(self.recorded()), ignored_settings.MAX_EVENTS)

	def test_the_site_config_turns_it_off(self):
		with patch.dict(frappe.local.conf, {"ignored_settings_check": 0}):
			self.assertEqual(self.write(), "Wrote 1 file(s): src/App.vue")
		self.assertEqual(self.recorded(), [])

	def test_a_failure_leaves_the_write_and_its_reply_alone(self):
		with patch.object(ignored_settings, "check", side_effect=RuntimeError("broken")):
			self.assertEqual(self.write(self.BAD + "\n"), "Wrote 1 file(s): src/App.vue")
		self.assertTrue(self.call("read_files", paths=["src/App.vue"]))

	def test_a_version_without_a_list_is_silent(self):
		self.assertEqual(ignored_settings.settings_of("0.0.0"), {})
		with patch.object(ignored_settings, "settings_of", return_value={}):
			self.assertEqual(self.write(), "Wrote 1 file(s): src/App.vue")

	def test_a_write_of_too_much_text_is_read_in_part(self):
		with patch.object(ignored_settings, "MAX_CHARS", len(self.BAD) - 1):
			self.assertEqual(self.write(), "Wrote 1 file(s): src/App.vue")
