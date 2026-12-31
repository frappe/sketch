# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The organisation screen and the way to it in the top bar, in a real browser.

`organisation_screen.mjs` loads the pages as three people. One is at an organisation nobody shared with, one at an
organisation with 26 shared prototypes and none of their own, and one is at no organisation. The top bar's middle
option shows for the second alone. My prototypes stays the first-use screen, with no tabs, for everyone who owns
nothing and has nothing shared by invitation.

Screenshots go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the built frontend is
absent. A skip is not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase

from sketch import access, organisation
from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "organisation_screen.mjs"
SHARED = 26
OURS, THEIRS = "Personal", "Public"


class TestOrganisationScreen(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		token = frappe.generate_hash(length=6)
		cls.quiet = f"d2t-quiet-{token}.example"
		# Longer than a phone's bar has room for.
		cls.busy = f"d2t-very-long-company-name-{token}.example"
		cls.name = f"D2t Very Long Company Name {token.capitalize()}"
		people = {}
		for who, domain in (
			("orgquiet", cls.quiet),
			("orgbusy", cls.busy),
			("orgowner", cls.busy),
			("orgpages", cls.busy),
			("orgnone", ""),
		):
			people[who] = utils.make_user(who, f"d2t{who}")
			cls.addClassCleanup(utils.drop_user, people[who])
			if domain:
				organisation.confirm(people[who], f"{who}@{domain}", organisation.CODE)
				cls.addClassCleanup(organisation.forget, people[who])
		for number in range(SHARED):
			# The first two are somebody else's: a prototype and a Page.
			who = people["orgpages" if number < 2 else "orgowner"]
			doc = utils.make_prototype(
				who, f"d2t-org-{number}", access=access.DOMAIN, title=f"Shared {number:02}"
			)
			if number == 1:
				frappe.db.set_value("Sketch Prototype", doc.name, "is_page", 1)
			cls.addClassCleanup(utils.drop_prototype, doc.name)
		frappe.db.commit()

		sids = []
		for who in ("orgquiet", "orgbusy", "orgnone"):
			sid, _ = open_session(people[who])
			cls.addClassCleanup(delete_session, sid)
			sids.append(sid)
		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-organisation-")
		os.makedirs(shots, exist_ok=True)

		run = utils.run_node(
			SCRIPT,
			utils.playwright_entry(utils.playwright_root()),
			utils.site_host(),
			str(utils.webserver_port()),
			*sids,
			shots,
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	def say(self) -> str:
		return json.dumps(self.answer, indent=1)[:6000]

	def test_nothing_shared_is_first_use_with_no_tabs_and_no_way_there(self):
		home = self.answer["quietHome"]
		self.assertEqual((home["path"], home["tabs"], home["bar"]), ("/", 0, [OURS, THEIRS]), self.say())
		self.assertTrue(home["firstUse"], self.say())
		self.assertFalse(home["tabsSeen"], "the tabs flashed while the page loaded")

	def test_the_address_opened_anyway_says_nothing_is_shared(self):
		page = self.answer["quietScreen"]
		self.assertEqual((page["path"], page["cards"]), ("/organisation", 0), self.say())
		self.assertIn(f"Nothing shared with {self.quiet} yet", page["text"])

	def test_what_colleagues_shared_is_a_page_of_its_own(self):
		home = self.answer["busyHome"]
		self.assertEqual((home["tabs"], home["bar"]), (0, [OURS, THEIRS, self.name]), self.say())
		self.assertTrue(home["firstUse"], "colleagues' prototypes are not this person's own")
		self.assertFalse(home["tabsSeen"], "the tabs flashed while the page loaded")

		opened = self.answer["busyPicked"]
		self.assertEqual((opened["path"], opened["current"]), ("/organisation", self.name), self.say())

	def test_the_bar_does_not_move_down_when_the_organisation_appears(self):
		self.assertEqual(len(set(self.answer["busyHome"]["barHeights"])), 1, self.say())

	def test_more_come_as_the_reader_scrolls_and_the_search_asks_the_server(self):
		self.assertEqual(self.answer["busyPicked"]["cards"], 24, self.say())
		self.assertEqual(self.answer["busyScrolled"], SHARED, self.say())
		self.assertEqual(self.answer["busyFound"], ["Shared 07"], self.say())
		self.assertIn('No prototypes match "nothing like it"', self.answer["busyNotFound"], self.say())

	def test_the_tabs_and_the_person_combine_and_stay_in_the_address(self):
		seen = self.answer["busyFilters"]
		self.assertEqual(seen["all"]["tabs"], ["All 26", "Prototypes 25", "Pages 1"], self.say())
		self.assertEqual(seen["pages"]["titles"], ["Shared 01"], self.say())
		self.assertEqual(seen["pages"]["address"], "?tab=pages", self.say())
		self.assertEqual(seen["person"]["tabs"], ["All 2", "Prototypes 1", "Pages 1"], self.say())
		self.assertEqual(sorted(seen["person"]["titles"]), ["Shared 00", "Shared 01"], self.say())
		self.assertEqual(seen["person"]["address"], "?owner=d2torgpages", self.say())
		self.assertEqual(seen["both"]["titles"], ["Shared 01"], self.say())
		self.assertRegex(seen["none"]["text"], 'No pages by .+ match "nothing like it"', self.say())
		self.assertEqual((seen["cleared"]["titles"], seen["cleared"]["address"]), (["Shared 01"], "?tab=pages"), self.say())

	def test_a_person_with_nothing_here_is_dropped_from_the_address(self):
		seen = self.answer["busyFilters"]["unknown"]
		self.assertEqual((seen["address"], len(seen["titles"])), ("", 24), self.say())

	def test_with_no_organisation_the_address_leads_to_my_prototypes(self):
		page = self.answer["noneScreen"]
		self.assertEqual((page["path"], page["bar"]), ("/", [OURS, THEIRS]), self.say())

	def test_adding_a_work_email_in_settings_says_it_is_confirmed(self):
		found = self.answer["workEmail"]
		self.assertEqual((found["toast"], found["form"]), (1, 0), self.say())

	def test_resend_stays_locked_for_as_long_as_the_server_says(self):
		self.assertRegex(self.answer["workEmail"]["locked"], "^Resend in [67]s$", self.say())

	def test_the_bar_fits_at_every_width_with_a_long_domain(self):
		for at in self.answer["busyWidths"]:
			with self.subTest(width=at["width"]):
				self.assertFalse(at["outside"] or at["overlap"], at)
				self.assertEqual(at["title"], self.busy)
				self.assertGreater(at["domainWidth"], 50, "room for a short name in full on the narrowest phone")
				self.assertEqual(at["names"], [OURS, THEIRS, self.name])

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
