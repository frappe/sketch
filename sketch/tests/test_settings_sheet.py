# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Settings on a phone: one bottom sheet with pages in it (`runtime/shared/AppDialog.vue`), in a real browser with touch.

The people are real rows and so is every answer, but one that the script holds back to look at the wait. Screenshots go
to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the built frontend is absent. A skip is
not a pass.
"""

import json
import os
import tempfile
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user
from frappe.utils import now_datetime

from sketch import organisation, organisation_people
from sketch.tests import utils
from sketch.tests.test_organisation_people import PeopleCase
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

SCRIPT = "settings_sheet.mjs"
MANY = 203
LONG_AGO = "2020-01-01 00:00:00"
LONG_NAME = "Maximiliana Wolfeschlegelsteinhausenbergerdorff-Featherstonehaugh"


class TestSettingsSheet(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		cls.token = frappe.generate_hash(length=5)
		cls.domain = f"meridian-{cls.token}.example"
		cls.long = f"the-very-long-named-international-trading-company-{cls.token}.example"
		for domain in (cls.domain, cls.long):
			cls.addClassCleanup(PeopleCase.drop_domain, domain)
		cls.make_people()
		frappe.db.commit()

		shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-settings-sheet-")
		os.makedirs(shots, exist_ok=True)
		setup = {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sids": {label: cls.sign_in(user) for label, user in cls.users.items()},
			"shots": shots,
			"domain": cls.domain,
			"farDown": "Person 040",
			"longName": LONG_NAME,
		}
		run = utils.run_node(
			SCRIPT, utils.playwright_entry(utils.playwright_root()), json.dumps(setup), timeout=900
		)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	@classmethod
	def sign_in(cls, user: str) -> str:
		sid, _csrf = open_session(user)
		cls.addClassCleanup(delete_session, sid)
		return sid

	@classmethod
	def person(cls, label: str, name: str, at: str = "") -> str:
		user = utils.make_user(f"{label}-{cls.token}", f"{label}-{cls.token}")
		cls.addClassCleanup(utils.drop_user, user)
		frappe.db.set_value("User", user, {"full_name": name, "creation": LONG_AGO})
		if at:
			organisation.confirm(user, f"{label}@{at}", organisation.CODE)
		return user

	@classmethod
	def make_people(cls):
		cls.users = {
			"admin": cls.person("milo", "Milo Hart", cls.domain),
			"none": cls.person("nia", "Nia Okafor"),
			"longest": cls.person("max", LONG_NAME, cls.long),
		}
		second = cls.person("ana", "Ana Rao", cls.domain)
		cls.person("bart", "Bartholomew Christopher Montgomery-Cholmondeley the Younger", cls.long)
		with set_user(cls.users["admin"]):
			organisation_people.become_admin(cls.domain)
			organisation_people.make_admin(cls.domain, f"ana@{cls.domain}")
		with set_user(cls.users["longest"]):
			organisation_people.become_admin(cls.long)
		cls.second = second

		now = now_datetime()
		people = [(f"d2t-sheet-{n}-{cls.token}@example.com", n) for n in range(MANY - 2)]
		frappe.db.bulk_insert(
			"User",
			fields=["name", "email", "username", "full_name", "enabled", "creation", "modified"],
			values=[
				(user, user, f"sheet-{n}-{cls.token}", f"Person {n:03}", 1, LONG_AGO, now)
				for user, n in people
			],
		)
		cls.addClassCleanup(cls.drop_people)
		frappe.db.bulk_insert(
			organisation.CONFIRMED,
			fields=["name", "email", "mailbox", "domain", "user", "source", "creation", "modified"],
			values=[
				(*[f"p{n:03}@{cls.domain}"] * 3, cls.domain, user, organisation.CODE, now, now)
				for user, n in people
			],
		)

	@classmethod
	def drop_people(cls):
		frappe.db.delete("User", {"name": ["like", f"d2t-sheet-%-{cls.token}@example.com"]})
		frappe.db.commit()

	def say(self) -> str:
		return json.dumps({k: v for k, v in self.answer.items() if k != "fits"}, indent=1)[:9000]

	def test_the_gear_opens_the_list(self):
		seen = self.answer["list"]
		self.assertEqual((seen["title"], seen["back"]), ("Settings", 0), self.say())
		self.assertEqual(seen["rows"], ["Profile", f"Organisation {MANY}", "Appearance", "Agents"])
		self.assertEqual(seen["groups"], ["Account", "Sketch"])
		self.assertGreaterEqual(seen["shortest"], 44)

	def test_a_section_is_a_page_with_a_way_back(self):
		seen = self.answer["section"]
		self.assertEqual((seen["title"], seen["back"], seen["dialogs"]), ("Profile", 1, 1), self.say())
		self.assertGreaterEqual(min(seen["target"]), 44)
		self.assertEqual((seen["after"], seen["focus"]), ("Settings", "Profile"))

	def test_closing_it(self):
		self.assertEqual(self.answer["closed"], {"outside": 0, "swipe": 0, "escape": 0}, self.say())

	def test_a_link_opens_its_section_over_the_list(self):
		seen = self.answer["link"]
		self.assertEqual((seen["title"], seen["after"]), ("Agents", "Settings"), self.say())
		self.assertEqual((seen["path"], seen["plain"]), ("/", "Settings"), "closing leaves the address")

	def test_invite_is_the_third_page_of_the_same_sheet(self):
		seen = self.answer["invite"]
		self.assertEqual(seen["titles"], ["Invite people", "Organisation", "Settings"], self.say())
		self.assertEqual((seen["dialogs"], seen["typing"]), (1, True), "and the field has the focus")
		self.assertEqual(seen["buttons"], ["Send invite", "Cancel"], "the main action on top")
		self.assertEqual((seen["wide"], seen["tall"]), (True, True))

	def test_removing_from_a_members_menu_comes_back_to_the_same_place(self):
		seen = self.answer["remove"]
		self.assertEqual(
			(seen["title"], seen["dialogs"], seen["menus"]), ("Remove Person 040?", 1, 0), self.say()
		)
		self.assertGreater(seen["before"], 500, "far down the list")
		self.assertEqual((seen["back"], seen["focus"]), (seen["before"], "Actions for Person 040"))

	def test_nothing_interrupts_a_page_at_work(self):
		seen = self.answer["busy"]
		held = {"title": "Remove Person 040?", "dialogs": 1, "moved": 0}
		for way in ("swipe", "outside", "escape"):
			with self.subTest(way=way):
				self.assertEqual(seen[way], held, self.say())
		self.assertTrue(seen["backOff"])
		self.assertEqual((seen["after"], seen["gone"]), ("Organisation", 0), "then back to the page before")
		self.assertAlmostEqual(seen["scroll"], self.answer["remove"]["before"], delta=80)

	def test_a_swipe_on_a_scrolled_list_scrolls_it(self):
		seen = self.answer["scrolled"]
		self.assertLess(seen["after"], seen["before"], self.say())
		self.assertEqual(seen["title"], "Organisation")

	def test_a_press_on_a_toast_leaves_the_sheet_open(self):
		self.assertEqual(self.answer["toast"], {"title": "Organisation", "toasts": 0}, self.say())

	def test_the_keyboard_covers_neither_the_sheet_nor_the_field(self):
		seen = self.answer["keyboard"]
		self.assertLessEqual(seen["bottom"], seen["room"], self.say())
		self.assertGreaterEqual(seen["top"], 0)
		self.assertTrue(seen["field"], "the field is between the title and the buttons")
		self.assertEqual(seen["after"], "")

	def test_turning_the_phone_keeps_the_panel_and_what_was_typed(self):
		seen = self.answer["turned"]
		self.assertEqual((seen["wide"], seen["sheets"]), ("tara", 0), self.say())
		self.assertEqual((seen["narrow"], seen["title"], seen["dialogs"]), ("tara", "Invite people", 1))
		self.assertEqual((seen["name"], seen["nameTitle"]), ("Milo H", "Profile"))

	def test_questions_from_code_are_pages_too(self):
		seen = self.answer["questions"]
		self.assertEqual((seen["title"], seen["dialogs"]), ("Regenerate token?", 1), self.say())
		self.assertEqual(seen["buttons"], ["Regenerate", "Cancel"])
		self.assertEqual((seen["cancelled"], seen["done"]), ("Agents", "Agents"))
		self.assertEqual(seen["stepDown"], "Stop being admin?")

	def test_deleting_the_account_is_a_page_too(self):
		self.assertEqual(self.answer["delete"], {"title": "Delete your account?", "dialogs": 1}, self.say())

	def test_from_640px_it_is_the_dialog(self):
		self.assertEqual(self.answer["wide"], {"sheets": 0, "tabs": 4, "stacked": 2}, self.say())

	def test_every_page_fits_its_screen(self):
		for name, seen in self.answer["fits"].items():
			with self.subTest(page=name):
				under = seen.pop("under")
				self.assertEqual(seen, {"sideways": False, "out": [], "tall": True, "short": False})
				self.assertGreaterEqual(under, 32, "room for the finger under the last control")

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
