# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The parts of `sketch:ui`, used in a browser (`ui_parts_frame.mjs`) with the records real apps have: a value missing, a
stage nobody listed, a control inside a link. It runs on every built Runtime, since the parts are one source for all.

Skips when node, Playwright, a built Runtime or the web server is absent. A skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.tests import IntegrationTestCase

from sketch import prototype, runtime_assets
from sketch.tests import utils

#: `/shop` pages are in a site with a nav on top, `/crm` pages in an app with a sidebar, the others in an app of one page.
#: `/solo` is one page beside a sidebar, and `/own` has no shell at all.
APP = """<script setup>
import { AppShell } from 'sketch:ui'
const one = [{ label: 'Parts', to: '/' }], shop = [{ label: 'Orders', to: '/shop/list' }, { label: 'Order', to: '/shop/order' }]
const crm = [
  { label: 'Deals', to: '/crm/deals', count: 9 }, { label: 'People', to: '/crm/people' }, { label: 'Calls', to: '/crm/calls' }, { label: 'Mail', to: '/crm/mail' }, { label: 'Reports', to: '/crm/reports' },
  { label: 'Pinned', items: [{ label: 'Northlight', to: '/crm/deals/1' }] },
]
const foot = [{ label: 'Settings', to: '/crm/settings' }], records = [{ label: 'Records', items: [{ label: 'Northlight', to: '/crm/deals/1' }, { label: 'Fernwood', to: '/crm/deals/2' }, { label: 'Ada', to: '/crm/people' }] }]
</script>
<template>
  <RouterView v-if="$route.path === '/own'" />
  <AppShell v-else-if="$route.path.startsWith('/shop')" name="Shop" :nav="shop" layout="top"><template #actions><button>Sign in</button></template></AppShell>
  <AppShell v-else-if="$route.path.startsWith('/crm')" name="Crm" :user="{ name: 'Mei Lin', sub: 'Sales' }" :nav="crm" :bottom="foot" :search="records" />
  <AppShell v-else-if="$route.path === '/solo'" name="Solo" layout="sidebar" :user="{ name: 'Mei Lin' }" :nav="[{ label: 'Pipeline', to: '/solo' }]" />
  <AppShell v-else name="Lab" :nav="one" accent="red" />
</template>
"""
ROUTER = """import Links from './pages/Links.vue'
import Values from './pages/Values.vue'
import Week from './pages/Week.vue'
import Narrow from './pages/Narrow.vue'
import Own from './pages/Own.vue'
import Fill from './pages/Fill.vue'
import Order from './pages/Order.vue'
import Crm from './pages/Crm.vue'
import Map from './pages/Map.vue'
export default [
  { path: '/', component: Values }, { path: '/links', component: Links }, { path: '/gone', component: Own }, { path: '/week', component: Week },
  { path: '/narrow', component: Narrow }, { path: '/own', component: Own }, { path: '/fill', component: Fill }, { path: '/shop/list', component: Fill }, { path: '/shop/order', component: Order },
  { path: '/solo', component: Fill }, { path: '/crm/calls', component: Map }, { path: '/crm/:page/:id?', component: Crm },
]
"""
FILL = """<script setup>
import { Button } from 'frappe-ui'
import { Page } from 'sketch:ui'
</script>
<template><Page title="Pipeline" fill><template #actions><Button label="Add deal" /></template><p>The board</p></Page></template>
"""
ORDER = """<script setup>
import { Button } from 'frappe-ui'
import { Fields, Page, RecordHeader } from 'sketch:ui'
</script>
<template>
  <Page title="Order 42" :back="{ label: 'Orders', to: '/shop/list' }">
    <template #actions><Button label="Cancel order" /></template><template #panel><Fields :items="[{ label: 'Total', value: 9 }]" /></template>
    <RecordHeader title="Order 42" />
  </Page>
</template>
"""
CRM = """<script setup>
import { Page, Toolbar } from 'sketch:ui'
const few = ['All', 'Open', 'Won'], many = ['Everything', 'Waiting for a reply', 'Won this month', 'Lost this month', 'Archived']
const tabs = (labels) => labels.map((label) => ({ label, value: label }))
</script>
<template>
  <Page :title="$route.params.id ? `Deal ${$route.params.id}` : $route.params.page" :back="$route.params.id ? { label: 'Deals', to: '/crm/deals' } : undefined">
    <div data-test="few"><Toolbar tab="All" :tabs="tabs(few)" /></div>
    <div data-test="many"><Toolbar tab="Everything" :tabs="tabs(many)" /></div>
  </Page>
</template>
"""
MAP = """<script setup>
import { Scene } from 'sketch:ui'
</script>
<template><Scene title="Calls"><template #picture><svg /></template><p>On the map</p></Scene></template>
"""
OWN = """<script setup>
import { Stats } from 'sketch:ui'
</script>
<template><div data-test="strip"><Stats look="strip" :items="[{ label: 'Open', value: 3 }, { label: 'Closed', value: 9 }]" /></div></template>
"""
NARROW = """<script setup>
import { ref } from 'vue'
import { Attachment, Composer, MediaCard, Priority, Status } from 'sketch:ui'
const text = ref('')
const long = 'Waiting for the approval of the finance team'
</script>
<template>
  <div style="width: 296px"><Composer v-model="text" compact placeholder="Ask about this customer, their orders or invoices" /></div>
  <div data-test="cut" class="flex flex-col" style="width: 120px; padding: 0 8px"><Status :label="long" /><Priority :label="long" /></div>
  <div data-test="file"><Attachment name="A contract with a very long name for one file.pdf" size="2 MB" removable /></div>
  <div data-test="badge" style="width: 200px"><MediaCard title="Room" :badge="long" /></div>
</template>
"""
WEEK = """<script setup>
import { Page, Week } from 'sketch:ui'
const items = [{ id: 1, day: 0, start: 6, end: 7, title: 'Early' }, { id: 2, day: 1, start: 20.5, end: 21.5, title: 'Late' }, { id: 3, day: 1, start: 9, end: 10, title: 'Usual' }]
</script>
<template><Page title="Week" fill><Week :days="[{ label: 'Mon' }, { label: 'Tue' }]" :items="items" /></Page></template>
"""
LINKS = """<script setup>
import { ref } from 'vue'
import { Button, Checkbox } from 'frappe-ui'
import { Card, DataTable, Page, Row } from 'sketch:ui'
const hits = ref(0), ticked = ref(false), done = ref(false)
</script>
<template>
  <Page title="Links">
    <div data-test="row"><Row title="Invoice 12" to="/gone"><template #end><Button label="Remind" @click="hits++" /><Checkbox v-model="ticked" label="Paid" /></template></Row></div>
    <div data-test="table"><DataTable :rows="[{ id: 1, name: 'Lamp', act: 1 }]" :columns="[{ key: 'name', label: 'Name' }, { key: 'act', label: 'Do' }]" :to="() => '/gone'"><template #cell-act><Button label="Order" @click="hits++" /></template><template #actions><Checkbox v-model="done" label="Done" /></template></DataTable></div>
    <div data-test="card"><Card title="Plan" to="/gone"><Button label="Compare" @click="hits++" /><template #action><Button label="Renew" @click="hits++" /></template></Card></div>
    <pre data-test="state">{{ JSON.stringify([hits, ticked, done]) }}</pre>
  </Page>
</template>
"""
VALUES = """<script setup>
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { Board, BoardCard, Chart, DataTable, Fields, Page, Row, Rows, Tasks, Toolbar } from 'sketch:ui'
const rows = [
  { id: 1, name: 'a', due: '2026-12-20', part: 50, team: 'Ops' }, { id: 2, name: 'b', team: 'Legal' }, { id: 3, name: 'c', due: '2026-12-01', part: 0, team: 'Ops' },
  { id: 4, name: 'd', due: '2026-12-05', part: 9 }, { id: 5, name: 'e', due: null, part: 9, team: '' },
]
const columns = [{ key: 'name', label: 'Name' }, { key: 'due', label: 'Due', type: 'date', sortable: true }, { key: 'part', label: 'Part', type: 'progress' }]
const groups = [{ value: 'Ops', label: 'Operations' }]
const chores = ref([{ id: 1, title: 'One' }, { id: 2, title: 'Two' }])
const todo = ref([{ id: 1, title: 'With', done: false }, { id: 2, title: 'Without' }])
</script>
<template>
  <Page title="Values"><div class="space-y-6">
    <div data-test="bar"><Toolbar :filters="[{ key: 'by', label: 'By', icon: 'lucide-user', options: ['Mei Lin'] }]"><div class="flex"><Button label="Sort" /><button>Plain</button></div><p>3 waiting <b>too long</b></p></Toolbar></div>
    <div data-test="sorted"><DataTable :rows="rows" :columns="columns" /></div>
    <div data-test="table-groups"><DataTable :rows="rows" :columns="columns" :groups="groups" group-by="team" /></div>
    <div data-test="row-groups"><Rows :items="rows" :groups="groups" group-by="team"><template #default="{ item }"><Row :title="item.name" /></template></Rows></div>
    <div data-test="tasks"><Tasks :items="chores" /><button data-test="again" @click="chores = chores.map((c) => ({ ...c }))">Again</button><button data-test="next" @click="chores = [{ id: 1, title: 'One' }, { id: 3, title: 'Three', done: true }]">Next</button></div>
    <div data-test="todo"><Row v-for="t in todo" :key="t.id" v-model:done="t.done" :title="t.title" /><pre>{{ JSON.stringify(todo.map((t) => t.done)) }}</pre></div>
    <div data-test="fields"><Fields :items="[{ label: 'Open', value: 0 }, { label: 'Phone', value: '' }, { label: 'Team', value: [], type: 'people' }]" /></div>
    <div data-test="share"><Chart kind="share" title="Share" :data="[{ n: 'A', v: '12' }, { n: 'B', v: '30' }]" x="n" y="v" /></div>
    <div data-test="board"><Board :stages="[{ value: 'a', label: 'New' }]" :items="[{ id: 1, s: 'a' }, { id: 2, s: 'z' }]" :stage-of="(i) => i.s"><template #default="{ item }"><BoardCard :title="`Card ${item.id}`" /></template></Board></div>
  </div></Page>
</template>
"""
TREE = {
	"src/App.vue": APP,
	"src/router.ts": ROUTER,
	**{
		f"src/pages/{name}.vue": page
		for name, page in {
			"Values": VALUES,
			"Links": LINKS,
			"Week": WEEK,
			"Narrow": NARROW,
			"Own": OWN,
			"Fill": FILL,
			"Order": ORDER,
			"Crm": CRM,
			"Map": MAP,
		}.items()
	},
}


def pins() -> list[str]:
	"""The built Runtimes that have the parts."""
	root = runtime_assets.runtimes_root()
	return [pin for pin in prototype.available_pins() if os.path.isfile(os.path.join(root, pin, "ui.js"))]


class TestUiParts(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("uiparts", "d2tuiparts")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		cls.answers = {pin: cls.use(pin) for pin in pins()}
		if not cls.answers:
			raise unittest.SkipTest("no built Runtime has sketch:ui; run runtime/build-all.sh")

	@classmethod
	def use(cls, pin: str) -> dict:
		slug = f"d2t-ui-parts-{pin.replace('.', '-')}"
		doc = utils.make_prototype(cls.owner, slug, files=TREE, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, doc.name)
		frappe.db.set_value("Sketch Prototype", doc.name, "pin", pin)
		frappe.db.commit()

		run = utils.run_node(
			"ui_parts_frame.mjs",
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			f"/u/{utils.username_of(cls.owner)}/{slug}?frame=1",
			timeout=180,
		)
		if run.returncode:
			raise AssertionError(f"ui_parts_frame.mjs failed on {pin}: {run.stderr[-1500:]}")
		return json.loads(run.stdout)

	def check(self, key: str, expected) -> None:
		for pin, answer in self.answers.items():
			with self.subTest(pin=pin):
				self.assertEqual(answer[key], expected)

	def test_it_runs_clean(self):
		self.check("status", "ok")
		self.check("errors", [])

	def test_a_placeholder_that_wraps_does_not_freeze_a_compact_composer(self):
		self.check("composer", "answers")

	def test_a_page_under_a_top_nav_keeps_its_title_back_link_and_actions(self):
		for width in ("1200", "390"):
			self.check(f"fill {width}", {"titles": ["Pipeline"], "words": ["Add deal", "Pipeline"]})
			self.check(f"shop {width}", {"titles": ["Pipeline"], "words": ["Add deal", "Pipeline"]})
			self.check(f"order {width}", {"titles": ["Order 42"], "words": ["Cancel order", "Order 42", "Orders"]})

	def test_on_a_phone_a_title_opens_the_menu_and_a_group_opens_inside_it(self):
		self.check("menu", ["Deals 9", "People", "Calls", "Mail", "Reports", "Pinned 1"])
		self.check("menu group", ["Northlight"])
		self.check("menu picked", ["#/crm/deals/1", 0])

	def test_on_a_phone_holding_the_current_tab_opens_the_menu(self):
		self.check("holds", {"hold": [1, "#/crm/deals"], "tap": [0, "#/crm/deals"], "drag": [0, "#/crm/deals"], "other": [0, "#/crm/people"]})

	def test_on_a_phone_search_is_a_sheet_and_finds_a_pinned_record_once(self):
		self.check("search", ["Northlight"])
		self.check("search opened", "#/crm/deals/1")

	def test_search_finds_a_page_that_a_record_links_to(self):
		self.check("search page", ["People"])

	def test_on_a_phone_back_leaves_no_sheet_over_another_page(self):
		self.check("back", {"menu": ["#/crm/people", 0], "search": ["#/crm/people", 0]})

	def test_on_a_phone_a_scene_has_the_bar_of_a_page(self):
		self.check("scene", ["Calls, all pages", "Search"])

	def test_on_a_phone_an_app_of_one_page_keeps_its_account(self):
		self.check("solo", ["Pipeline", "Add deal", "Account: Mei Lin"])

	def test_on_a_phone_the_last_tab_is_a_profile_with_the_foot_of_the_sidebar(self):
		self.check("tabs", ["Deals", "People", "Calls", "Mail", "Profile"])
		self.check("profile", ["Mei Lin", "Sales", "Appearance", "Settings", "Log out"])
		self.check("profile back", ["#/crm/settings", "Profile", True])
		self.check("profile left", ["#/crm/deals", False])

	def test_on_a_phone_tabs_fill_the_line_and_long_ones_scroll(self):
		self.check("toolbar", {"few": {"fills": True, "equal": True, "cut": 0, "scrolls": False}, "many": {"fills": True, "equal": False, "cut": 0, "scrolls": True}})

	def test_on_a_phone_a_site_keeps_its_brand_and_actions(self):
		self.check("site", ["Shop", "Sign in"])

	def test_the_toolbar_keeps_a_control_in_a_box_and_drops_words(self):
		self.check("bar", ["Sort", "Plain"])

	def test_only_person_puts_faces_in_a_filter(self):
		self.check("faces", 0)

	def test_a_control_in_a_linked_row_does_not_open_the_link(self):
		self.check("held", ["#/links", [4, True, True]])
		self.check("opened", "#/gone")

	def test_tasks_follow_their_items_and_keep_a_tick(self):
		self.check("tasks", {"ticked": [True, False], "again": [True, False], "next": [True, True]})

	def test_a_row_with_no_done_yet_can_be_ticked(self):
		self.check("todo", [False, True])

	def test_rows_with_no_value_sort_last_both_ways(self):
		self.check("up", ["c", "d", "a", "b", "e"])
		self.check("down", ["a", "d", "c", "b", "e"])

	def test_missing_progress_is_a_dash(self):
		self.check("progress", ["50%", "–", "0%", "9%", "9%"])

	def test_a_figure_keeps_its_width_when_the_words_shorten(self):
		roomy, tight, none = self.answers[next(iter(self.answers))]["tracks"]
		self.assertEqual(roomy, ["minmax(19.60rem,2fr)", "minmax(9.80rem,1fr)", "minmax(6.50rem,0.6fr)", "120px"])
		self.assertEqual(none, ["minmax(10.00rem,2fr)", "minmax(5.50rem,1fr)", "minmax(5.60rem,0.6fr)", "120px"])
		self.assertEqual(tight[2:], none[2:])

	def test_a_phone_keeps_the_column_that_says_most(self):
		self.check("phone column", ["money", "progress", "status", "due", None])

	def test_records_in_no_listed_group_come_last(self):
		self.check("table groups", ["Operations 2", "Legal 1", "Other 2"])
		self.check("row groups", ["Operations 2", "Legal 1", "Other 2"])

	def test_the_board_says_when_a_card_has_no_column(self):
		self.check("board", '1 of the board\'s cards show nowhere: "z" is not one of its stages')

	def test_the_week_reaches_its_earliest_and_latest_thing(self):
		self.check("week", {"Early": True, "Usual": True, "Late": True})

	def test_a_zero_is_a_value(self):
		self.check("fields", ["0", "Empty", "Empty"])

	def test_shares_of_numeric_strings_add_up(self):
		self.check("share", ["29%", "71%"])

	def test_red_is_an_accent(self):
		self.check("accent", True)

	def test_the_parts_have_their_styles_without_the_shell(self):
		self.check("strip", True)

	def test_a_long_label_ends_in_an_ellipsis_and_keeps_the_remove_button(self):
		self.check("cut", [True, True])
		self.check("remove", True)

	def test_a_long_badge_stays_on_its_picture(self):
		self.check("badge", True)
