# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""How a screen looks: the `sketch:ui` parts, the example app the design skill shows, and the faults `check` measures.

The example app is the page every agent starts from, so it is rendered here from the skill files themselves: if a part
changes under it, or a line of it is wrong, this fails before an agent copies it.
"""

import re
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sketch import checkd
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
	routes = {"Home": "/", "Client": "/clients/:id"}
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
		routes = ["/", "/invoices", "/clients/1", "/projects", "/workshops", "/reports", "/inbox", "/assistant"]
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

	def test_text_cut_without_an_ellipsis_is_reported(self):
		self.assertIn(
			"text-cut",
			self.page(
				"d2t-looks-cut",
				"<div style='width: 60px; overflow: hidden; white-space: nowrap'>Quarterly revenue report</div>",
			),
		)

	def test_a_border_inside_a_border_is_reported(self):
		card = "border: 1px solid #ddd; border-radius: 12px; padding: 16px"
		inner = f"<div style='{card}'>Tidewell<br>$84,200<br>Active</div>"
		self.assertIn("frame-in-frame", self.page("d2t-looks-frames", f"<div style='{card}'>Clients{inner}</div>"))
		gray = "<div style='background: #f7f7f7; border-radius: 12px; padding: 16px'>Tidewell<br>$84,200</div>"
		self.assertNotIn("frame-in-frame", self.page("d2t-looks-gray", f"<div style='{card}'>Clients{gray}</div>"))

	def test_a_gray_card_with_a_border_is_reported(self):
		style = "border: 1px solid #ddd; background: #f7f7f7; padding: 16px"
		self.assertIn("fill-and-border", self.page("d2t-looks-both", f"<div style='{style}'>Tidewell<br>$84,200<br>Active</div>"))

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

	def test_every_option_of_a_set_is_drawn_and_measured(self):
		files = {
			"src/App.vue": "<template><RouterView /></template>",
			"src/router.ts": ROUTER,
			"src/Page.vue": "<script setup>import { Variants } from 'sketch:variants'</script><template><Variants name=\"Order card\"><template #plain><p>Order 12</p></template><template #wide><p style='width: 2400px'>Order 12</p></template></Variants></template>",
		}
		result = self.check("d2t-looks-options", files)
		self.assertEqual(result["visited"], ["/", "/?v=order-card.wide"])
		self.assertEqual([(look["route"], look["kind"]) for look in result["looks"] if look["kind"] == "page-too-wide"], [("/?v=order-card.wide", "page-too-wide")])

	def test_a_screen_left_half_empty_is_reported(self):
		page = "<main style='padding: 20px 300px'><h1>Orders</h1><p>Twelve today</p></main>"
		self.assertEqual(self.page("d2t-looks-empty", page), ["half-empty"])
		self.assertEqual(self.page("d2t-looks-short", page.replace("<main", "<main data-short")), [])
