# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Core's @mention search answers Desk users only, whatever name and route it is called by (`sketch.mention_search`)."""

import frappe
from frappe.desk import search
from frappe.tests import IntegrationTestCase

from sketch.tests import utils
from sketch.tests.test_viewer_api import open_session

NAME = "frappe.desk.search.get_names_for_mentions"
#: Every module of Frappe that holds the same function under a name of its own.
OTHER_NAMES = ("frappe.tests.test_search.get_names_for_mentions",)
ROUTES = ("/api/method/{}?", "/api/v1/method/{}?", "/api/v2/method/{}?") + (
	("/?cmd={}&",) if utils.RUNS_CMD else ()
)


class TestMentionSearch(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.reader = utils.make_user("mentions", "d2tmentions")
		cls.addClassCleanup(utils.drop_user, cls.reader)
		cls.manager = utils.make_user("mentionsdesk", "d2tmentionsdesk")
		cls.addClassCleanup(utils.drop_user, cls.manager)
		frappe.get_doc("User", cls.manager).add_roles("System Manager")
		frappe.db.commit()

	def setUp(self):
		# What a worker that has served no request yet starts with.
		frappe.whitelisted.add(search.get_names_for_mentions)
		self.addCleanup(frappe.whitelisted.discard, search.get_names_for_mentions)

	def ask(self, name: str, route: str, sid: str):
		return utils.app_get(f"{route.format(name)}search_term=mentionsdesk", {"Cookie": f"sid={sid}"})

	def test_no_name_and_no_route_answers_a_person_without_desk(self):
		sid, _token = open_session(self.reader)
		for name in (NAME, *OTHER_NAMES):
			for route in ROUTES:
				with self.subTest(name=name, route=route):
					response = self.ask(name, route, sid)
					self.assertEqual(response.status_code, 403, response.text[:400])

	def test_a_desk_manager_keeps_it(self):
		sid, _token = open_session(self.manager)
		for route in ROUTES:
			with self.subTest(route=route):
				response = self.ask(NAME, route, sid)
				self.assertEqual(response.status_code, 200, response.text[:400])
				answer = response.json.get("message", response.json.get("data"))
				self.assertIn(self.manager, [row["id"] for row in answer])
