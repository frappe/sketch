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

	def test_a_screen_left_half_empty_is_reported(self):
		page = "<main style='padding: 20px 300px'><h1>Orders</h1><p>Twelve today</p></main>"
		self.assertEqual(self.page("d2t-looks-empty", page), ["half-empty"])
		self.assertEqual(self.page("d2t-looks-short", page.replace("<main", "<main data-short")), [])
