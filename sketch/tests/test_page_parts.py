# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The parts of a Page (`sketch:page`, runtime/page/) in a real browser, on every Runtime a Prototype can pin.

The Runtime makes a page's styles after it mounts, so everything on it moves once it is drawn. A link to a section must
still land on it, and must keep the route and the query it was opened with. The parts must hold real content: long words,
nothing, one, twelve.

`page_parts.mjs` opens the pages below and reports what it saw.

Skips when node, Playwright or the web server is absent. A skip is not a pass.
"""

import json
import os
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import pages, prototype
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session

SCRIPT = "page_parts.mjs"

SECTIONS = ("answer", "causes", "stops", "next")

LONG = """<script setup lang="ts">
import { Heading, PageLayout } from 'sketch:page'
const sections = [{ id: 'answer', label: 'Answer' }, { id: 'causes', label: 'Causes' }, { id: 'stops', label: 'Stops' }, { id: 'next', label: 'Next' }]
</script>

<template>
  <PageLayout :sections="sections">
    <template #header><Heading :level="1">Night buses</Heading><p>See <a href="#stops">every stop</a>.</p></template>
    <section v-for="s in sections" :id="s.id" :key="s.id">
      <Heading :level="2">{{ s.label }}</Heading>
      <p v-for="n in 14" :key="n" class="mt-5 text-p-base">Line {{ n }} of {{ s.label }}, long enough to read.</p>
    </section>
  </PageLayout>
</template>
"""

MISSING = """<script setup lang="ts">
import { PageLayout } from 'sketch:page'
</script>

<template>
  <PageLayout :sections="[{ id: 'here', label: 'Here' }, { id: 'gone', label: 'Gone' }]"><section id="here">Here</section></PageLayout>
</template>
"""

FULL = """<script setup lang="ts">
import { Bars, BigNumber, Cards, Facts, Fold, HandMark, Heading, PageLayout, PageTable, Rich, Rows, Spans, Steps } from 'sketch:page'
const long = 'A label that goes on for much longer than anybody planned when they drew the first version'
const word = 'src/components/settings/notifications/DeliveryPreferencesPanel.vue'
const pen = 'this is where most people give up and call the help desk'
const twelve = Array.from({ length: 12 }, (_, i) => i)
</script>

<template>
  <PageLayout>
    <template #header><Heading :level="1">Parts with {{ word }}</Heading></template>
    <section class="space-y-6">
      <BigNumber id="long-number" value="1,240,000" :text="long" :count="3" :of="1200" circle />
      <BigNumber value="0" text="left" />
      <Steps id="six" :steps="[{ title: 'One' }, ...twelve.slice(0, 5).map((i) => ({ title: `Internationalisation ${i}`, text: long }))]" :mark="5" :pen="pen" />
      <Steps id="explained" :steps="[{ title: long, text: long, example: 'First' }, { title: 'No example', text: word }, { title: 'Only a picture' }]" :mark="1" :pen="pen">
        <template #example-3><p id="drawn">Drawn</p></template>
      </Steps>
      <Steps id="twelve" :steps="twelve.map((i) => ({ title: `Step ${i}` }))" :mark="0" :pen="pen" />
      <Spans id="spans" from="22:00" to="06:00" :ticks="twelve.slice(0, 8).map((i) => `0${i}:00`.slice(-5))" :pen="pen" :rows="[{ label: long, text: long, spans: [{ from: '21:00', to: '23:00' }, { from: '23:30', to: '00:30', tone: 'red' }] }]" />
      <Spans id="midnight" from="00:00" to="24:00" :pen="pen" :rows="[{ label: 'Outage', spans: [{ from: '03:00', to: '03:00' }, { from: '22:30', to: '00:00', tone: 'red' }] }]" />
      <Spans id="late" from="09:00" to="23:00" :rows="[{ label: 'Late shift', spans: [{ from: '22:00', to: '01:00' }] }]" />
      <Spans id="before" from="00:00" to="12:00" :rows="[{ label: 'Since last night', spans: [{ from: '22:00', to: '03:00' }, { from: '13:00', to: '14:00' }] }]" />
      <Bars id="zero" :bars="[{ label: 'Nothing', value: 0 }]" />
      <Bars id="bars" :bars="[{ label: long, value: 200, text: long }, { label: 'Nothing', value: 0 }, { label: 'Half', value: 100 }]" />
      <Rows id="rows" :rows="[{ title: 'Two words', meta: ['Night operations desk', '16 December'], badge: 'Waiting for review' }, { title: long, note: word, meta: ['Depot'] }, { title: 'No facts' }]" />
      <Facts :rows="[{ value: 0, label: 'lost' }, { value: 'Internationalisation', label: '`' + word + '`' }]" />
      <Cards numbered :cards="[{ title: long, text: '`' + word + '`' }, { title: 'B', points: [word] }, { title: 'C' }]" />
      <Cards :cards="[{ title: 'Alone' }]" />
      <Fold :summary="long"><p id="folded"><Rich :text="`Inside ${word}`" /></p></Fold>
      <p><HandMark>{{ long }}</HandMark></p>
      <PageTable :columns="[{ label: 'Name', width: '2fr' }, { label: 'n', width: '1fr', number: true }]" :rows="[[long + long, 0], [long, 0]]" />
      <p id="marks"><Rich text="**Stops at `Stopped`** and `**` stays" /></p>
      <p id="star"><Rich text="**Use `SELECT *`** now, **`a ** b` too**, **5` wide** and 2 * 3" /></p>
    </section>
  </PageLayout>
</template>
"""

CHART = """<script setup lang="ts">
import { Chart, PageLayout } from 'sketch:page'
const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const points = (count: number) => Array.from({ length: count }, (_, i) => ({ label: names[i % 7], value: i === 5 ? undefined : 10 + i, mark: i === 2 }))
</script>

<template>
  <PageLayout>
    <Chart id="week" :points="points(7)" marked="Stand broken" unit="repairs" />
    <Chart id="small" :points="[{ label: 'Mon', value: 1000 }, { label: 'Tue', value: 3 }]" />
    <Chart id="fortnight" :points="points(14)" />
    <Chart id="month" :points="points(30)" marked="Sale" />
  </PageLayout>
</template>
"""

SCREENS = """<script setup lang="ts">
import { Fix, PageLayout, Screen } from 'sketch:page'
const shot = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800"><rect width="1200" height="800" fill="silver"/></svg>')
const long = 'This one goes on for far longer than a note in pen ever should'
</script>

<template>
  <PageLayout wide>
    <section id="marked">
      <Screen :src="shot" alt="Marked" :notes="[
        { x: 10, y: 40, width: 20, height: 10, text: 'Which one is All?' },
        { x: 10, y: 42, width: 5, height: 5, text: long },
        { x: 5, y: 44, width: 5, height: 5, text: 'Same height as the others' },
        { x: 80, y: 90, width: 15, height: 8, text: 'Keep this', good: true },
      ]" />
    </section>
    <section id="cropped">
      <Screen :src="shot" alt="Cropped" :crop="{ x: 50, y: 50, width: 50, height: 25 }" :notes="[{ x: 75, y: 50, width: 25, height: 25, text: 'Half of it' }]" />
      <Fix title="Say what it costs" :now="{ src: shot, alt: 'Now', crop: { x: 0, y: 0, width: 50, height: 10 } }"><p id="anew">£25.15</p></Fix>
    </section>
  </PageLayout>
</template>
"""

# Notes and a crop that change after a click, and full page pictures `now` has to find the size of.
CHANGING = """<script setup lang="ts">
import { ref } from 'vue'
import { Fix, PageLayout, Screen } from 'sketch:page'
const drawn = (width: number, height: number) => 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}"><rect width="100%" height="100%" fill="silver"/></svg>`)
const all = [
  { x: 10, y: 10, width: 10, height: 10, text: 'One' },
  { x: 60, y: 40, width: 10, height: 10, text: 'Two' },
  { x: 30, y: 60, width: 10, height: 10, text: 'Three', good: true },
]
const notes = ref(all)
const crop = ref()
</script>

<template>
  <PageLayout wide>
    <button @click="notes = all.slice(0, 2)">Fewer</button>
    <button @click="notes = [...all, { x: 80, y: 80, width: 10, height: 10, text: 'Four' }]">More</button>
    <button @click="notes = all.slice(0, 1), crop = { x: 0, y: 0, width: 50, height: 25 }">Crop</button>
    <section id="changing"><Screen :src="drawn(1200, 800)" alt="Changing" :notes="notes" :crop="crop" /></section>
    <section id="long"><Screen :src="drawn(1280, 5000)" alt="Long" :notes="[all[0]]" /></section>
    <section id="tall"><Screen :src="drawn(390, 844)" alt="Tall" :notes="[all[0]]" /></section>
    <section id="page"><Fix title="Whole page" :now="{ src: drawn(1280, 3200), alt: 'Page', crop: { x: 0, y: 0, width: 25, height: 5 } }">New</Fix></section>
    <section id="phone"><Fix title="Phone" :now="{ src: drawn(1170, 2532), alt: 'Phone', crop: { x: 0, y: 0, width: 50, height: 5 } }">New</Fix></section>
    <section id="told"><Fix title="Told" :now="{ src: drawn(1600, 900), alt: 'Told', screen: 800, crop: { x: 0, y: 0, width: 50, height: 5 } }">New</Fix></section>
  </PageLayout>
</template>
"""

BAD_SCREENS = """<script setup lang="ts">
import { PageLayout, Screen } from 'sketch:page'
</script>

<template>
  <PageLayout wide>
    <Screen src="" alt="Gone" :notes="[{ x: 640, y: 20, width: 90, height: 40, text: 'In pixels' }]" />
    <Screen src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/%3E" alt="Part" :crop="{ x: 50, y: 50, width: 50, height: 50 }" :notes="[{ x: 10, y: 10, width: 9, height: 4, text: 'Cut away' }]" />
  </PageLayout>
</template>
"""

TREE = {
	"src/App.vue": pages.SETUP["src/App.vue"],
	"src/router.ts": (
		"import Long from './pages/Long.vue'\nimport Missing from './pages/Missing.vue'\nimport Full from './pages/Full.vue'\n"
		"import Chart from './pages/Chart.vue'\nimport Screens from './pages/Screens.vue'\n"
		"import BadScreens from './pages/BadScreens.vue'\nimport Changing from './pages/Changing.vue'\n\n"
		"export default [\n  { path: '/', component: Long },\n  { path: '/report/:year', component: Long },\n"
		"  { path: '/missing', component: Missing },\n  { path: '/full', component: Full },\n  { path: '/chart', component: Chart },\n"
		"  { path: '/screens', component: Screens },\n  { path: '/bad-screens', component: BadScreens },\n  { path: '/changing', component: Changing },\n]\n"
	),
	"src/pages/Long.vue": LONG,
	"src/pages/Missing.vue": MISSING,
	"src/pages/Full.vue": FULL,
	"src/pages/Chart.vue": CHART,
	"src/pages/Screens.vue": SCREENS,
	"src/pages/BadScreens.vue": BAD_SCREENS,
	"src/pages/Changing.vue": CHANGING,
}


class TestPageParts(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if reason:
			raise unittest.SkipTest(reason)

		cls.owner = utils.make_user("parts", "d2tparts")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		sid, _ = open_session(cls.owner)
		cls.addClassCleanup(delete_session, sid)
		cls.seen = {pin: cls.drive(pin, sid) for pin in prototype.available_pins()}

	@classmethod
	def drive(cls, pin: str, sid: str) -> dict:
		doc = utils.make_prototype(cls.owner, f"d2t-parts-{pin.replace('.', '-')}", files=TREE)
		frappe.db.set_value("Sketch Prototype", doc.name, "pin", pin)
		frappe.db.commit()
		entry = utils.playwright_entry(utils.playwright_root())
		viewer = f"/u/{utils.username_of(cls.owner)}/{doc.slug}"
		run = utils.run_node(SCRIPT, entry, utils.site_host(), str(utils.webserver_port()), viewer, sid)
		if run.returncode:
			raise AssertionError(f"{SCRIPT} failed on {pin}:\n{run.stdout[-2000:]}\n{run.stderr[-4000:]}")
		return json.loads(run.stdout)

	def on_every_runtime(self, key: str) -> list:
		return [seen[key] for seen in self.seen.values()]

	def test_a_step_shows_its_picture_without_a_line_of_example(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["drawn"], "Drawn")

	# ------------------------------------------------------- links to a section

	def assert_landed(self, state: dict, section: str, address: str):
		self.assertEqual(state["hash"], address, state)
		self.assertEqual(state["marked"], section.capitalize(), state)
		self.assertTrue(0 <= state["tops"][section] <= 80, state)

	def test_an_address_with_a_query_and_a_section_lands_on_it(self):
		for state in self.on_every_runtime("opened"):
			self.assert_landed(state, "causes", "#/?day=2#causes")

	def test_the_last_section_is_marked_though_it_cannot_reach_the_top(self):
		for state in self.on_every_runtime("last"):
			self.assertEqual((state["hash"], state["marked"]), ("#/?day=2#next", "Next"), state)

	def test_the_contents_list_keeps_the_route_and_the_query(self):
		for state in self.on_every_runtime("picked"):
			self.assert_landed(state, "stops", "#/report/2026?day=2#stops")

	def test_a_pick_scrolls_there_and_does_not_jump(self):
		for places in self.on_every_runtime("way"):
			self.assertGreater(places, 5)
		for places in self.on_every_runtime("stillWay"):
			self.assertEqual(places, 1, "less motion was asked for")

	def test_a_plain_link_in_the_text_stays_on_the_page(self):
		"""The router reads `<a href="#stops">` as the route /stops, and the page would go empty."""
		for state in self.on_every_runtime("followed"):
			self.assert_landed(state, "stops", "#/report/2026?day=2#stops")

	def test_the_mark_follows_the_reader(self):
		for state in self.on_every_runtime("scrolled"):
			self.assertEqual(state["marked"], "Answer", state)

	def test_a_phone_lands_clear_of_the_row_of_links(self):
		for state in self.on_every_runtime("phone"):
			self.assertEqual(state["hash"], "#/?day=2#causes", state)
			self.assertGreaterEqual(state["tops"]["causes"], state["navBottom"], state)

	def test_a_section_that_is_not_there_is_reported(self):
		for errors in self.on_every_runtime("missing"):
			self.assertEqual(len(errors), 1, errors)
			self.assertIn("no element of that id on the page: gone", errors[0])

	# --------------------------------------------------------------- the parts

	def test_nothing_runs_past_the_column(self):
		for full in self.on_every_runtime("full"):
			for width, state in full.items():
				with self.subTest(width=width):
					self.assertEqual(state["past"], [])
					self.assertEqual(state["scrollWidth"], int(width))

	def test_a_two_word_fact_stays_on_one_line(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["factLines"], [1, 1], full["1280"])

	def test_the_pen_covers_no_step(self):
		for full in self.on_every_runtime("full"):
			self.assertLessEqual(full["1280"]["penBottom"], full["1280"]["stepTop"], full["1280"])

	def test_more_than_six_steps_go_down_the_page(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual((full["1280"]["sixLefts"], full["1280"]["twelveLefts"]), (6, 1))

	def test_the_longest_bar_leaves_room_for_its_words(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["bars"], [50, 25])

	def test_nothing_draws_no_bar(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["zeroBars"], 0)

	def test_a_table_row_grows_with_its_words(self):
		for full in self.on_every_runtime("full"):
			for width, state in full.items():
				with self.subTest(width=width):
					self.assertGreaterEqual(state["cellRoom"], 0)

	def test_code_inside_strong_is_code(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(
				full["1280"]["marks"],
				"<strong>Stops at <code>Stopped</code></strong> and <code>**</code> stays",
			)

	def test_an_asterisk_in_code_does_not_end_the_strong_words_around_it(self):
		for full in self.on_every_runtime("full"):
			self.assertEqual(
				full["1280"]["star"],
				"<strong>Use <code>SELECT *</code></strong> now, <strong><code>a ** b</code> too</strong>, "
				"<strong>5` wide</strong> and 2 * 3",
			)

	def test_an_hour_before_the_start_stops_at_the_edge(self):
		"""22:00 to 06:00 is eight hours: 21:00 to 23:00 draws the first, and 23:30 to 00:30 crosses midnight."""
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["spans"], ["0/12", "19/12"])

	def test_a_span_that_ends_at_midnight_or_later_reaches_the_end_of_the_day(self):
		"""On a daytime axis too. One with no length stays the thinnest bar, and the pen points at the red one's middle."""
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["midnight"], ["13/0", "94/6"])
			self.assertEqual(full["1280"]["late"], ["93/7"])
			self.assertLessEqual(full["1280"]["penOff"], 2)

	def test_a_span_that_began_the_evening_before_draws_the_part_that_reaches_the_day(self):
		"""22:00 to 03:00 covers the first quarter of a morning. 13:00 to 14:00 is after it, so it stays at the edge."""
		for full in self.on_every_runtime("full"):
			self.assertEqual(full["1280"]["before"], ["0/25", "100/0"])

	def test_a_link_into_a_fold_opens_it(self):
		for opened in self.on_every_runtime("foldOpened"):
			self.assertTrue(opened)

	# --------------------------------------------------------- the screenshots

	def test_a_loop_holds_what_its_note_is_about(self):
		"""In px off the place asked for, on the whole screenshot and on a part of it. The loop stands 5px out."""
		for seen in self.on_every_runtime("screens"):
			for width, state in seen.items():
				with self.subTest(width=width):
					for off in state["loopsOff"]:
						self.assertLessEqual(off, 12, state)

	def test_no_note_covers_another_or_the_picture(self):
		for seen in self.on_every_runtime("screens"):
			for width, state in seen.items():
				with self.subTest(width=width):
					self.assertEqual(state["covered"], [])
					self.assertEqual(state["scrollWidth"], int(width))

	def test_an_arrow_joins_each_note_and_a_phone_has_numbers_instead(self):
		for seen in self.on_every_runtime("screens"):
			self.assertEqual((seen["1280"]["arrows"], seen["1280"]["numbers"]), (4, []))
			self.assertEqual((seen["390"]["arrows"], seen["390"]["numbers"]), (0, ["1", "2", "3", "4"]))

	def test_a_click_opens_the_screenshot_large_and_escape_closes_it(self):
		for seen in self.on_every_runtime("screens"):
			for width, state in seen.items():
				with self.subTest(width=width):
					self.assertEqual((state["larger"], state["closed"]), (True, True))

	def test_a_screenshot_that_is_not_there_and_a_note_outside_it_are_reported(self):
		for errors in self.on_every_runtime("badScreens"):
			self.assertEqual(len(errors), 3, errors)
			self.assertTrue(any("has no `src`" in e for e in errors), errors)
			self.assertTrue(any("0 to 100): In pixels" in e for e in errors), errors)
			self.assertTrue(any("0 to 100): Cut away" in e for e in errors), errors)

	def test_notes_and_the_crop_can_change_after_a_click(self):
		for seen in self.on_every_runtime("changing"):
			for width, state in seen.items():
				with self.subTest(width=width):
					self.assertEqual(
						[state[one]["loops"] for one in ("first", "fewer", "more", "crop")], [3, 2, 4, 1]
					)
					for one in ("first", "fewer", "more", "crop"):
						self.assertLessEqual(state[one]["off"], 12, state)

	def test_now_is_as_large_as_it_was_on_its_own_screen(self):
		for seen in self.on_every_runtime("changing"):
			self.assertEqual(seen["1280"]["now"], {"page": 320, "phone": 195, "told": 400})

	def test_a_screen_fits_the_window_and_a_whole_page_can_be_read(self):
		for seen in self.on_every_runtime("changing"):
			self.assertLessEqual(seen["1280"]["tall"]["height"], 602)
			self.assertGreaterEqual(seen["1280"]["long"]["width"], 558)

	def test_a_fix_stands_in_the_middle(self):
		for seen in self.on_every_runtime("changing"):
			for one, off in seen["1280"]["offMiddle"].items():
				with self.subTest(fix=one):
					self.assertLessEqual(off, 2, seen)

	# --------------------------------------------------------------- the chart

	def test_the_colours_are_frappe_uis_own_and_need_no_chart(self):
		"""The names come from frappe-ui's stylesheet. One that drops or renames a colour leaves the bars unpainted."""
		for colours in self.on_every_runtime("colours"):
			for theme, seen in colours.items():
				with self.subTest(theme=theme):
					self.assertEqual(seen["blue"], [seen["slot1"]], seen)
					self.assertEqual(seen["red"], [seen["slot9"]], seen)
			self.assertEqual(len({c for seen in colours.values() for c in (seen["slot1"], seen["slot9"])}), 4)

	def test_only_a_page_with_a_chart_loads_the_charts(self):
		for requests in self.on_every_runtime("chartRequests"):
			self.assertEqual(requests, {"long": 0, "full": 0, "chart": 1})

	def test_a_check_waits_until_the_chart_is_drawn(self):
		"""The page answers `check` before the charts have arrived. The step before its picture waits for them."""
		for chart in self.on_every_runtime("chart"):
			self.assertEqual(chart["before"], 0)
			self.assertEqual(chart["bars"]["week"], 6, "a day with no number has no bar")

	def test_the_names_under_a_chart_are_whole_without_a_chinese_font(self):
		for chart in self.on_every_runtime("chart"):
			self.assertEqual(chart["names"]["week"], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
			self.assertLessEqual(chart["cut"], 0.5)

	def test_two_weeks_with_the_same_names_are_two_weeks(self):
		for chart in self.on_every_runtime("chart"):
			self.assertEqual(chart["bars"]["fortnight"], 13)

	def test_a_number_with_no_room_in_its_bar_goes_above_it(self):
		for chart in self.on_every_runtime("chart"):
			self.assertEqual((chart["above"]["week"], chart["above"]["small"]), (False, True))

	def test_the_legend_is_there_only_when_the_page_says_what_red_is(self):
		for chart in self.on_every_runtime("chart"):
			self.assertEqual(
				chart["legends"],
				{"week": "OtherStand broken", "small": "", "fortnight": "", "month": "OtherSale"},
			)

	def test_the_numbers_can_be_read_without_the_picture(self):
		for chart in self.on_every_runtime("chart"):
			self.assertEqual(chart["text"][2], "Wed: 12 repairs (Stand broken)")
			self.assertEqual(chart["text"][5], "Sat: no number")

	# --------------------------------------------------------------- the fonts

	def test_the_fonts_come_from_the_runtime_and_only_when_used(self):
		for fonts in self.on_every_runtime("fonts"):
			self.assertTrue(any("Newsreader" in f for f in fonts["long"]), fonts)
			self.assertFalse(any("Caveat" in f for f in fonts["long"]), "no pen on that page")
			self.assertTrue(any("Caveat" in f for f in fonts["full"]), fonts)
			self.assertEqual(fonts["loaded"], ["Caveat", "Newsreader"])

	def test_no_other_site_is_asked_and_nothing_throws(self):
		for outside in self.on_every_runtime("outside"):
			self.assertEqual(outside, [])
		for errors in self.on_every_runtime("errors"):
			self.assertEqual(errors, [])
