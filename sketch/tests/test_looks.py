# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""How a screen looks: the `sketch:ui` parts, the example app the design skill shows, and the faults `check` measures.

The example app is the page every agent starts from, so it is rendered here from the skill files themselves: if a part
changes under it, or a line of it is wrong, this fails before an agent copies it.
"""

import json
import re
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sketch import checkd, custom_sizes
from sketch.mcp import tools
from sketch.tests import utils

DESIGN = Path(__file__).resolve().parents[1] / "skill" / "design"
PARTS = Path(__file__).resolve().parents[2] / "runtime" / "ui" / "index.ts"

ROUTER = """import Page from './Page.vue'

export default [{ path: '/', component: Page }]
"""


def example_app() -> dict[str, str]:
	"""The files of the example references, plus a router for the pages they hold."""
	files = {}
	for name in ("example.md", "more-screens.md", "assistant.md"):
		text = (DESIGN / "references" / name).read_text()
		files |= dict(re.findall(r"^## (src/\S+)\n\n```\w+\n(.*?)\n```$", text, re.S | re.M))
	pages = [Path(path).stem for path in files if path.startswith("src/pages/")]
	lines = [f"import {page} from './pages/{page}.vue'" for page in pages]
	routes = {"Invoices": "/", "Client": "/clients/:id"}
	lines.append(
		"export default ["
		+ ", ".join(f"{{ path: '{routes.get(p, '/' + p.lower())}', component: {p} }}" for p in pages)
		+ "]"
	)
	files["src/router.ts"] = "\n".join(lines)
	return files


class TestLooks(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		utils.require_webserver()
		utils.require_checkd_install()
		cls.owner = utils.make_user("looks", "d2tlooks")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.url = utils.start_checkd(cls)

	def check(self, slug: str, files: dict, **options) -> dict:
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		doc = utils.make_prototype(self.owner, slug, files=files)
		self.addCleanup(utils.drop_prototype, doc.name)
		frappe.set_user(self.owner)
		with patch.object(checkd, "URL", self.url):
			reply = tools.call_tool("check", {"prototype": doc.slug, **options})
		self.assertFalse(reply["isError"], reply)
		return reply["structuredContent"]

	def page(self, slug: str, template: str, script: str = "") -> list[str]:
		"""The kinds of fault one page shows."""
		files = {
			"src/App.vue": "<template><RouterView /></template>",
			"src/router.ts": ROUTER,
			"src/Page.vue": f"<script setup>{script}</script><template>{template}</template>",
		}
		result = self.check(slug, files)
		self.assertEqual(result["status"], "ok", result["errors"])
		return [look["kind"] for look in result["looks"]]

	def test_the_example_app_renders_with_no_fault(self):
		files = example_app()
		routes = ["/", "/wall", "/clients/1", "/desks", "/projects", "/workshops", "/reports", "/inbox", "/assistant"]
		self.assertEqual(len([f for f in files if f.startswith("src/pages/")]), len(routes))
		for name, viewport in (("desktop", {"width": 1280, "height": 800}), ("phone", {"width": 390, "height": 844})):
			with self.subTest(viewport=name):
				result = self.check(f"d2t-looks-{name}", files, routes=routes, viewport=viewport)
				self.assertEqual(result["status"], "ok", result["errors"])
				self.assertEqual(result["consoleErrors"], [])
				self.assertEqual(result["looks"], [])

	def test_the_design_skill_names_every_part(self):
		parts = re.findall(r"default as (\w+)", PARTS.read_text())
		skill = (DESIGN / "SKILL.md").read_text()
		self.assertGreater(len(parts), 20)
		for part in parts:
			with self.subTest(part=part):
				self.assertIn(f"`{part}`", skill)

	def test_a_page_wider_than_its_screen_is_reported(self):
		self.assertIn("page-too-wide", self.page("d2t-looks-wide", "<div style='width: 2000px'>Wide</div>"))

	def test_text_over_18px_is_reported(self):
		line = "<p style='font-size: {}px'>5 plants need water today</p>"
		self.assertIn("text-big", self.page("d2t-looks-big", line.format(24)))
		self.assertNotIn("text-big", self.page("d2t-looks-18", line.format(18)))

	def test_a_timer_may_be_large(self):
		dial = "<Dial title='12:30' :value='40' />"
		self.assertNotIn("text-big", self.page("d2t-looks-dial", dial, "import { Dial } from 'sketch:ui'"))

	def test_a_size_made_up_by_hand_is_reported(self):
		self.assertIn("custom-size", self.page("d2t-looks-sizes", "<p class='max-w-[60rem]'>Tidewell</p>"))
		self.assertNotIn("custom-size", self.page("d2t-looks-steps", "<p class='max-w-4xl'>Tidewell</p>"))

	def test_every_step_check_names_is_one_the_runtime_draws(self):
		"""`custom_sizes` keeps frappe-ui's scales by hand, so each step is measured on a page: the second route opens once every style is in."""
		scales = (
			("w", "width", custom_sizes.STEPS),
			("text", "fontSize", custom_sizes.TYPE),
			("rounded", "borderTopLeftRadius", custom_sizes.CORNERS),
			("max-w", "maxWidth", custom_sizes.WIDTHS),
		)
		steps = [[f"{utility}-{step}", prop, px] for utility, prop, scale in scales for px, step in scale.items()]
		probes = "".join(f'<i class="{name}" />' for name, _, _ in [*steps, ["rounded-full", "", 0]])
		script = f"""const px = (name, prop) => parseFloat(getComputedStyle(document.getElementsByClassName(name)[0])[prop])
			const wrong = {json.dumps(steps)}.filter(([name, prop, size]) => Math.abs(px(name, prop) - size) > 0.1).map(([name, prop]) => `${{name}} is ${{px(name, prop)}}px`)
			if (!(px('rounded-full', 'borderTopLeftRadius') > {custom_sizes.PILL_CORNER})) wrong.push('rounded-full')
			if (wrong.length) throw new Error(wrong.join(', '))"""
		files = {
			"src/App.vue": f"<template><div hidden>{probes}</div><RouterView /></template>",
			"src/router.ts": "import Steps from './Steps.vue'\nexport default [{ path: '/', component: { render: () => null } }, { path: '/steps', component: Steps }]",
			"src/Steps.vue": f"<script setup>{script}</script><template><p>Steps</p></template>",
		}
		result = self.check("d2t-looks-scale", files)
		self.assertEqual((result["status"], result["visited"]), ("ok", ["/", "/steps"]), result["errors"])

	def test_a_record_reads_down_one_narrow_column_with_no_frames(self):
		script = """import { nextTick, onMounted, ref } from 'vue'
			import { Page, Panel, RecordHeader } from 'sketch:ui'
			const wrong = ref(false)
			onMounted(async () => {
				await nextTick()
				const page = document.querySelector('[data-page]')
				wrong.value = !page.matches('.max-w-2xl') || !!page.querySelector('[data-ground]')
			})"""
		page = """<Page title='Fig'>{}<Panel title='Notes'>Water it</Panel><p v-if='wrong' style='font-size: 24px'>Framed</p>
			<template #panel>Facts</template></Page>"""
		header = "<RecordHeader title='Fig' />"
		self.assertNotIn("text-big", self.page("d2t-looks-record", page.format(header), script))
		self.assertIn("text-big", self.page("d2t-looks-no-record", page.format(""), script))

	def test_text_cut_without_an_ellipsis_is_reported(self):
		self.assertIn(
			"text-cut",
			self.page(
				"d2t-looks-cut",
				"<div style='width: 60px; overflow: hidden; white-space: nowrap'>Quarterly revenue report</div>",
			),
		)

	def test_an_inline_box_cuts_nothing(self):
		style = "overflow: hidden; text-overflow: ellipsis; white-space: nowrap; {}"
		label = "<p><span style='{}'>Overdue</span></p>"
		self.assertNotIn("text-squeezed", self.page("d2t-looks-inline", label.format(style.format(""))))
		self.assertIn("text-squeezed", self.page("d2t-looks-block", label.format(style.format("display: block; width: 20px"))))

	def test_a_border_inside_a_border_is_reported(self):
		card = "border: 1px solid #ddd; border-radius: 12px; padding: 16px"
		inner = f"<div style='{card}'>Tidewell<br>$84,200<br>Active</div>"
		self.assertIn("frame-in-frame", self.page("d2t-looks-frames", f"<div style='{card}'>Clients{inner}</div>"))
		gray = "<div style='background: #f7f7f7; border-radius: 12px; padding: 16px'>Tidewell<br>$84,200</div>"
		self.assertNotIn("frame-in-frame", self.page("d2t-looks-gray", f"<div style='{card}'>Clients{gray}</div>"))

	def test_a_gray_card_with_a_border_is_reported(self):
		style = "border: 1px solid #ddd; background: #f7f7f7; padding: 16px"
		self.assertIn("fill-and-border", self.page("d2t-looks-both", f"<div style='{style}'>Tidewell<br>$84,200<br>Active</div>"))

	def test_tinted_boxes_with_borders_are_reported(self):
		box = "<div style='width: 90px; height: 70px; background: #e6f4ff; border: {}'>Table 4</div>"
		self.assertIn("fill-and-border", self.page("d2t-looks-tables", box.format("1px solid #9cf") * 5))
		self.assertNotIn("fill-and-border", self.page("d2t-looks-tables-plain", box.format("0") * 5))

	def test_counts_over_a_working_screen_are_reported(self):
		script = "import { Stats } from 'sketch:ui'"
		counts = "<Stats :items=\"[{{ label: 'Free', value: 8 {0} }}, {{ label: 'Seated', value: 10 {0} }}]\" />"
		self.assertIn("figures-extra", self.page("d2t-looks-counts", counts.format(""), script))
		self.assertNotIn("figures-extra", self.page("d2t-looks-compared", counts.format(", delta: 4"), script))

	def test_a_canvas_stands_alone(self):
		script = "import { Canvas, CanvasItem, Page, Panel } from 'sketch:ui'"
		canvas = "<Canvas :legend=\"[{ label: 'Free', count: 2 }]\"><div class='grid grid-cols-4 gap-4'><CanvasItem v-for='n in 12' :key='n' :title='`Table ${n}`' sub='4 seats' tone='blue' class='h-24' /></div></Canvas>"
		self.assertEqual(self.page("d2t-looks-canvas", f"<Page title='Floor'>{canvas}</Page>", script), [])
		self.assertEqual(self.page("d2t-looks-canvas-panel", f"<Page title='Floor'><Panel title='Dining room'>{canvas}</Panel></Page>", script), [])

	def test_figures_the_page_already_says_are_reported(self):
		script = "import { Stats } from 'sketch:ui'"
		stats = "<Stats :items=\"[{ label: 'Longest', value: '164 days', delta: 4 }, { label: 'Best', value: '164 days', delta: 2 }]\" /><p>{0}</p>"
		self.assertIn("figures-twice", self.page("d2t-looks-twice", stats.replace("{0}", "Spanish, 164 days"), script))
		once = stats.replace("value: '164 days', delta: 2", "value: '87 days', delta: 2").replace("{0}", "Spanish")
		self.assertNotIn("figures-twice", self.page("d2t-looks-once", once, script))

	def test_a_card_alone_in_the_last_row_is_reported(self):
		grid = "<div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px'>{}</div>"
		card = "<div style='height: 100px; border: 1px solid #ddd; border-radius: 12px; padding: 16px'>Habit</div>"
		self.assertIn("card-alone", self.page("d2t-looks-alone", grid.format(card * 7)))
		self.assertNotIn("card-alone", self.page("d2t-looks-even", grid.format(card * 6)))

	def test_boxes_down_a_side_column_are_reported(self):
		script = "import { Page, Panel, Row } from 'sketch:ui'"
		box = "<div v-for='n in 4' :key='n' style='border: 1px solid #ddd; border-radius: 12px; padding: 10px'><Row :title='`Party ${n}`' sub='Waiting 5 min' icon='lucide-users' /></div>"
		page = "<Page title='Floor'><p>Tables</p><template #panel><Panel title='Waiting'>{}</Panel></template></Page>"
		self.assertIn("column-boxed", self.page("d2t-looks-column", page.format(box), script))

	def test_a_side_column_that_repeats_the_list_is_reported(self):
		script = "import { Page, Panel, Row, Rows } from 'sketch:ui'\nconst people = ['Mei Lin', 'Hana Sato', 'Leo Tan']"
		row = "<Rows :items='{}' #default='{{ item }}'><Row :title='item' sub='{}' icon='lucide-user' /></Rows>"
		page = "<Page title='Team'>{}<template #panel><Panel title='Back soon' flush>{}</Panel></template></Page>"
		self.assertIn("list-twice", self.page("d2t-looks-again", page.format(row.format("people", "Off"), row.format("people", "Back Monday")), script))
		other = script + "\nconst others = ['Amara Okafor', 'Tom Becker', 'Priya Nair']"
		self.assertNotIn("list-twice", self.page("d2t-looks-apart", page.format(row.format("people", "Off"), row.format("others", "Back Monday")), other))

	def test_one_list_alone_in_a_card_is_reported(self):
		script = "import { Page, Panel, Row, Rows } from 'sketch:ui'"
		rows = "<Rows :items='[1, 2, 3, 4, 5, 6, 7]' #default='{ item }'><Row :title='`Plant ${item}`' sub='Kitchen' icon='lucide-sprout' /></Rows>"
		self.assertIn("list-boxed", self.page("d2t-looks-boxed", f"<Page title='Plants'><Panel title='Water today' flush>{rows}</Panel></Page>", script))
		self.assertNotIn("list-boxed", self.page("d2t-looks-unboxed", f"<Page title='Plants'>{rows}</Page>", script))

	def test_the_layout_is_the_agents_own(self):
		"""An app may open on one list, on an overview, or on a picture beside the work: `check` reports faults, not layouts."""
		script = "import { Chart, Columns, Lead, Page, Panel, Row, Rows, Scene } from 'sketch:ui'\nconst week = [{ day: 'Mon', n: 2 }, { day: 'Tue', n: 4 }]"
		rows = "<Rows :items='[1, 2, 3, 4, 5, 6, 7]' #default='{ item }'><Row :title='`Plant ${item}`' sub='Kitchen' icon='lucide-sprout' /></Rows>"
		lead = "<Lead label='Water first' title='Monstera' sub='2 days late' />"
		chart = "<Chart title='This week' kind='bar' :data='week' x='day' y='n' />"
		self.assertEqual([], self.page("d2t-looks-bare", f"<Page title='Plants'>{rows}</Page>", script))
		self.assertEqual([], self.page("d2t-looks-led", f"<Page title='Plants'>{lead}{rows}</Page>", script))
		self.assertEqual([], self.page("d2t-looks-scene", f"<Scene title='Plants'><template #picture><svg viewBox='0 0 9 9'><rect width='4' height='4' /></svg></template>{rows}</Scene>", script))
		whole = f"<Page title='Plants' width='wide'><Columns>{lead}<Panel title='Today' flush>{rows}</Panel><template #side>{chart}</template></Columns></Page>"
		self.assertNotIn("cards-mixed", self.page("d2t-looks-whole", whole, script))

	def test_bars_of_one_length_are_reported(self):
		script = "import { Bars } from 'sketch:ui'"
		bars = "<Bars :items='[2, 2, %s].map((value, i) => ({ label: `Agent ${i}`, value }))' />"
		self.assertIn("figures-off", self.page("d2t-looks-even", bars % 2, script))
		self.assertNotIn("figures-off", self.page("d2t-looks-ranked", bars % 5, script))

	def test_a_column_of_dashes_is_reported(self):
		script = "import { DataTable } from 'sketch:ui'\nconst rows = Array.from({ length: 10 }, (_, id) => ({ id, name: `Person ${id}`, team: 'Design', back: id ? '' : 'Monday' }))"
		table = "<DataTable :rows='rows' :columns=\"[{ key: 'name', label: 'Person' }, { key: '%s', label: 'Column' }]\" />"
		self.assertIn("column-blank", self.page("d2t-looks-dashes", table % "back", script))
		self.assertNotIn("column-blank", self.page("d2t-looks-filled", table % "team", script))

	def test_rows_that_repeat_their_heading_are_reported(self):
		script = "import { Page, Row, Rows } from 'sketch:ui'\nconst plants = [1, 2, 3, 4, 5, 6, 7].map((id) => ({ id, when: 'Today', room: `Room ${id}` }))"
		page = "<Page title='Plants'><Rows :items='plants' group-by='when' #default='{ item }'><Row :title='`Plant ${item.id}`' :sub='%s' icon='lucide-sprout' /></Rows></Page>"
		self.assertIn("heading-twice", self.page("d2t-looks-said", page % "item.when", script))
		self.assertNotIn("heading-twice", self.page("d2t-looks-unsaid", page % "item.room", script))

	def test_the_same_black_button_on_every_card_is_reported(self):
		script = "import { Button } from 'frappe-ui'"
		buttons = "<Button v-for='n in {}' :key='n' variant='{}' label='Check in' />"
		self.assertIn("black-repeated", self.page("d2t-looks-black", buttons.format(4, "solid"), script))
		self.assertNotIn("black-repeated", self.page("d2t-looks-one-black", buttons.format(1, "solid") + buttons.format(4, "subtle"), script))

	def test_a_button_larger_than_the_default_is_reported(self):
		script = "import { Button } from 'frappe-ui'"
		self.assertIn("button-big", self.page("d2t-looks-big-button", "<Button size='lg' label='Check in' />", script))
		self.assertNotIn("button-big", self.page("d2t-looks-button", "<Button label='Check in' /><Button size='lg' icon='lucide-x' label='Close' />", script))

	def test_a_sidebar_that_repeats_the_page_is_reported(self):
		names = "const names = ['Run', 'Read', 'Stretch', 'Guitar', 'Journal']"
		nav = "[{ label: 'Streaks', to: '/' }, { label: 'Habits', items: names.map((label) => ({ label, to: `/${label}` })) }]"
		files = {
			"src/App.vue": f"<script setup>\nimport {{ AppShell }} from 'sketch:ui'\n{names}\nconst nav = {nav}\n</script>\n<template><AppShell name='Streaks' :nav='nav' /></template>",
			"src/router.ts": ROUTER,
			"src/Page.vue": f"<script setup>{names}</script><template><p v-for='n in names' :key='n'>{{{{ n }}}}</p></template>",
		}
		self.assertIn("list-twice", [look["kind"] for look in self.check("d2t-looks-pinned", files)["looks"]])

	def test_a_page_anyone_opens_needs_no_user(self):
		script = "import { AppShell } from 'sketch:ui'"
		for layout in ("top", "sidebar"):
			with self.subTest(layout=layout):
				self.assertEqual(self.page(f"d2t-looks-open-{layout}", f"<AppShell name='Northlight' layout='{layout}' :nav='[]' />", script), [])

	def test_a_gray_card_beside_an_outlined_one_is_reported(self):
		base = "width: 240px; height: 100px; border-radius: 12px; box-sizing: border-box"
		outlined, gray = f"<div style='{base}; border: 1px solid #ddd'>Revenue</div>", f"<div style='{base}; background: #f7f7f7'>Orders</div>"
		row = "<div style='display: flex; gap: 16px'>{}</div>"
		self.assertIn("cards-mixed", self.page("d2t-looks-mixed", row.format(outlined + gray)))
		self.assertNotIn("cards-mixed", self.page("d2t-looks-same", row.format(gray + gray)))

	def test_a_made_up_class_is_reported(self):
		label = "<p class='{} rounded-4 px-2 text-p-sm-medium'>Oakland</p>"
		self.assertIn("class-unknown", self.page("d2t-looks-madeup", label.format("text-ink-white")))
		self.assertNotIn("class-unknown", self.page("d2t-looks-real", label.format("text-ink-base")))

	def test_pale_coloured_text_is_reported(self):
		self.assertIn("text-pale", self.page("d2t-looks-pale", "<p style='color: #f5a3a3'>Two days late</p>"))
		self.assertNotIn("text-pale", self.page("d2t-looks-red", "<p style='color: #c42121'>Two days late</p>"))

	def test_text_on_text_is_reported(self):
		self.assertIn(
			"text-overlap",
			self.page(
				"d2t-looks-overlap",
				"<div style='position: relative'><p>First line of text</p><p style='position: absolute; top: 2px'>Second line of text</p></div>",
			),
		)

	def test_a_header_off_its_column_is_reported(self):
		script = "import { List, ListCell, ListHeader, ListHeaderCell, ListRow } from 'frappe-ui/list'"
		template = """<List :columns="['1fr', '1fr']"><ListHeader><ListHeaderCell>Name</ListHeaderCell><ListHeaderCell>City</ListHeaderCell></ListHeader>
			<ListRow value="1"><ListCell><span style="margin-left: 12px">Tidewell</span></ListCell><ListCell>Lisbon</ListCell></ListRow></List>"""
		self.assertIn("header-off", self.page("d2t-looks-header", template, script))

	def test_uneven_padding_in_a_card_is_reported(self):
		card = "<section style='width: 420px; border: 1px solid #ddd; border-radius: 10px; padding: {}'>{}</section>"
		row = "<a style='display: block; border-radius: 8px; padding: 12px' class='hover:bg-surface-gray-2'>Invoice 1048, Tidewell</a>" * 3
		self.assertIn("padding-uneven", self.page("d2t-looks-rowtop", card.format("0 4px 4px", row)))
		self.assertNotIn("padding-uneven", self.page("d2t-looks-roweven", card.format("4px", row)))
		text = "<h2>Tidewell</h2><p>Brand refresh, due on Friday</p>"
		self.assertIn("padding-uneven", self.page("d2t-looks-edge", card.format("16px 0", text)))
		self.assertNotIn("padding-uneven", self.page("d2t-looks-padded", card.format("16px", text)))

	def test_a_card_left_mostly_blank_is_reported(self):
		card = "<section style='width: 420px; height: {}px; border: 1px solid #ddd; border-radius: 10px; padding: 16px'><h2>Next steps</h2><p>Call Tidewell</p></section>"
		self.assertIn("card-hollow", self.page("d2t-looks-hollow", card.format(420)))
		self.assertNotIn("card-hollow", self.page("d2t-looks-full", card.format(110)))

	def test_a_column_that_ends_far_above_the_next_is_reported(self):
		card = "<section style='height: {}px; border: 1px solid #ddd; border-radius: 10px; padding: 16px'>Tidewell</section>"
		pair = "<div style='display: grid; grid-template-columns: 1fr 1fr; gap: 16px'><div>{}</div><div>{}</div></div>"
		self.assertIn("column-short", self.page("d2t-looks-short-col", pair.format(card.format(150), card.format(600))))
		self.assertNotIn("column-short", self.page("d2t-looks-even-col", pair.format(card.format(560), card.format(600))))

	def test_a_picture_that_is_a_column_is_as_long_as_it_is_drawn(self):
		text = "<div style='width: 500px; height: 640px'><p>Tidewell</p><p style='margin-top: 560px'>Lisbon</p></div>"
		pair = "<div style='width: 2000px; display: flex; gap: 16px'>{}{}</div>"
		for tag in ("svg", "canvas", "img src='data:,'"):
			with self.subTest(tag=tag):
				tall = self.page("d2t-looks-picture", pair.format(text, f"<{tag} style='width: 400px; height: 640px' />"))
				self.assertIn("page-too-wide", tall)
				self.assertNotIn("column-short", tall)
				self.assertNotIn("not-measured", tall)
				self.assertIn("column-short", self.page("d2t-looks-low-picture", pair.format(text, f"<{tag} style='width: 400px; height: 100px' />")))

	def test_titles_cut_on_card_after_card_are_reported(self):
		card = "<h3 style='width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600'>Maplewood three-bed search {}</h3>"
		self.assertIn("titles-cut", self.page("d2t-looks-cut-titles", "".join(card.format(n) for n in range(3))))

	def test_bars_that_are_all_alike_are_reported(self):
		script = "import { Progress } from 'frappe-ui'"
		bars = "<div style='width: 300px'><Progress v-for='v in [{}]' :key='v' :value='v' size='md' /></div>"
		self.assertIn("bars-same", self.page("d2t-looks-bars", bars.format("60, 61, 62, 63"), script))
		self.assertNotIn("bars-same", self.page("d2t-looks-bars-real", bars.format("20, 45, 62, 90"), script))

	def test_figures_with_the_same_line_are_reported(self):
		script = "import { Stats } from 'sketch:ui'"
		figures = "<Stats :items=\"[{{ label: 'Sales', value: '$52,300', spark: [3, 5, 4, 7, 9] }}, {{ label: 'Orders', value: 412, spark: {} }}]\" />"
		self.assertIn("figures-off", self.page("d2t-looks-twins", figures.format("[30, 50, 40, 70, 90]"), script))
		self.assertNotIn("figures-off", self.page("d2t-looks-own", figures.format("[30, 24, 40, 38, 41]"), script))

	def test_a_rows_buttons_never_cover_its_last_figure(self):
		script = "import { Button } from 'frappe-ui'; import { DataTable, Page } from 'sketch:ui'; const rows = Array.from({ length: 12 }, (_, i) => ({ id: i, name: `Tenant ${i}`, rent: 1200 + i * 135 }))"
		template = "<Page title='Rent'><DataTable :rows='rows' :columns=\"[{ key: 'name', label: 'Tenant' }, { key: 'rent', label: 'Rent', type: 'money' }]\"><template #actions><Button label='Send a reminder' /><Button label='Record payment' /></template></DataTable></Page>"
		self.assertEqual(self.page("d2t-looks-buttons", template, script), [])

	def test_the_faults_left_out_are_counted(self):
		names = " ".join(f"text-ink-made-{n}" for n in range(5))
		result = self.check("d2t-looks-more", {"src/App.vue": f"<template><p class='{names}'>Oakland</p></template>", "src/router.ts": "export default [{ path: '/', component: {} }]"})
		messages = [look["message"] for look in result["looks"] if look["kind"] in ("class-unknown", "more")]
		self.assertEqual(len(messages), 3)
		self.assertIn("3 more fault(s) on this page", messages[-1])

	def test_every_option_of_a_set_is_drawn_and_measured(self):
		files = {
			"src/App.vue": "<template><RouterView /></template>",
			"src/router.ts": ROUTER,
			"src/Page.vue": "<script setup>import { Variants } from 'sketch:variants'</script><template><Variants name=\"Order card\"><template #plain><p>Order 12</p></template><template #wide><p style='width: 2400px'>Order 12</p></template></Variants></template>",
		}
		result = self.check("d2t-looks-options", files)
		self.assertEqual(result["visited"], ["/", "/?v=order-card.wide"])
		self.assertEqual([(look["route"], look["kind"]) for look in result["looks"] if look["kind"] == "page-too-wide"], [("/?v=order-card.wide", "page-too-wide")])

	def test_a_short_list_that_is_complete_is_not_half_empty(self):
		page = "<main style='padding: 20px 300px'><h1>Habits</h1><ul>{}</ul></main>"
		self.assertNotIn("half-empty", self.page("d2t-looks-six", page.format("<li style='height: 44px'>Read 20 pages</li>" * 6)))

	def test_a_screen_left_half_empty_is_reported(self):
		page = "<main style='padding: 20px 300px'><h1>Orders</h1><p>Twelve today</p></main>"
		self.assertEqual(self.page("d2t-looks-empty", page), ["half-empty"])
		self.assertEqual(self.page("d2t-looks-short", page.replace("<main", "<main data-short")), [])
