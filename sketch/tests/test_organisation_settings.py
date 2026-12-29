# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Settings → Organisation and the join link, in a real browser (`organisation_settings.mjs`).

The people, the prototypes and the invites are real rows, and so is every answer the pages get but the two the script
names. A code is planted instead of emailed, so confirming one runs the real check.

Screenshots of every state go to `SKETCH_SHOTS` when it is set. Skips when node, Playwright, the web server or the
built frontend is absent. A skip is not a pass.
"""

import json
import os
import tempfile
import time
import unittest

import frappe
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase, set_user
from frappe.utils import add_days, now_datetime

from sketch import access, organisation, organisation_people, personal_email, sharing, sign_in
from sketch.tests import utils
from sketch.tests.test_organisation_people import PeopleCase
from sketch.tests.test_viewer_api import open_session
from sketch.viewer import SHELL_HTML

PAGE = {
	"src/App.vue": "<template><main>Gita's page</main></template>\n",
	"src/router.ts": "export default []\n",
}

SCRIPT = "organisation_settings.mjs"
CODE = "123456"
MANY = 213
#: Core stops new accounts after 60 in an hour, and the script makes one for real.
LONG_AGO = "2020-01-01 00:00:00"

PEOPLE = {
	"ana": "Ana Rao",
	"bob": "Bob Fischer",
	"mei": "Mei Tanaka",
	"kofi": "Kofi Mensah",
	"lena": "Lena Novak",
	"gone": "Priya Shah",
	"taken": "Tom Becker",
}


class TestOrganisationSettings(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reason = utils.node_reason() or utils.webserver_reason()
		if not reason and not os.path.isfile(frappe.get_app_path("sketch", *SHELL_HTML)):
			reason = "the frontend is not built"
		if reason:
			raise unittest.SkipTest(reason)

		token = frappe.generate_hash(length=5)
		cls.domain = f"lumenworks-{token}.example"
		cls.quiet = f"northwind-{token}.example"
		cls.fresh = f"kestrel-{token}.example"
		# As long as a domain a company would really have, and then some.
		cls.long = f"the-very-long-named-international-trading-company-{token}.example"
		cls.crowd = f"meridian-{token}.example"
		cls.ten = f"alderwick-{token}.example"
		cls.managed = f"harbourline-{token}.example"
		cls.shared = f"tidewater-{token}.example"
		cls.github = f"fernhill-{token}.example"
		cls.inboxes = f"larkspur-{token}.example"
		cls.name = organisation.name_of(cls.domain)
		for domain in (
			cls.domain,
			cls.quiet,
			cls.fresh,
			cls.long,
			cls.crowd,
			cls.ten,
			cls.managed,
			cls.shared,
			cls.github,
			cls.inboxes,
		):
			cls.addClassCleanup(PeopleCase.drop_domain, domain)

		cls.users, cls.token = {}, token
		cls.make_the_organisation()
		cls.make_the_others()
		cls.make_ten()
		cls.make_two_organisations()
		cls.make_named_by_github()
		cls.make_shared_inboxes()
		frappe.db.commit()

		cls.shots = os.environ.get("SKETCH_SHOTS") or tempfile.mkdtemp(prefix="sketch-organisation-settings-")
		os.makedirs(cls.shots, exist_ok=True)
		run = utils.run_node(
			SCRIPT,
			utils.playwright_entry(utils.playwright_root()),
			json.dumps(cls.script_setup()),
			timeout=1200,
		)
		# What the browser changed is read from here on.
		frappe.db.rollback()
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answer = json.loads(run.stdout)
		if cls.answer.get("fatal"):
			raise AssertionError(f"{SCRIPT} stopped:\n{json.dumps(cls.answer, indent=1)[-6000:]}")

	# ------------------------------------------------------------ the people

	@classmethod
	def person(cls, label: str, name: str, at: str = "") -> str:
		"""An account that signs in with a private address, with `label@at` confirmed."""
		user = utils.make_user(f"{label}-{cls.token}", f"{label}-{cls.token}")
		cls.addClassCleanup(utils.drop_user, user)
		first, _, last = name.partition(" ")
		frappe.db.set_value(
			"User", user, {"first_name": first, "last_name": last, "full_name": name, "creation": LONG_AGO}
		)
		if at:
			organisation.confirm(user, f"{label}@{at}", organisation.CODE)
		cls.users[label] = user
		return user

	@classmethod
	def make_the_organisation(cls):
		for label, name in PEOPLE.items():
			cls.person(label, name, "" if label == "taken" else cls.domain)
		# Tom's account is the work address itself, not one that was added to a private login.
		cls.taken = f"d2t-taken-{cls.token}@{cls.domain}"
		organisation.confirm(cls.users["taken"], cls.taken, organisation.CODE)

		ana = cls.users["ana"]
		with set_user(ana):
			organisation_people.become_admin(cls.domain)
		for number, title in enumerate(("Checkout", "Onboarding", "Pricing page")):
			doc = utils.make_prototype(ana, f"d2t-shared-{number}", access=access.DOMAIN, title=title)
			cls.addClassCleanup(utils.drop_prototype, doc.name)
			if number < 2:
				with set_user(ana):
					sharing.invite(doc, sharing.username_of(cls.users["bob"]))
		# Removed, and then the account deleted: the address is nobody's, and still out.
		left = cls.person("left", "Theo Lang", cls.domain)
		with set_user(ana):
			organisation_people.remove_member(cls.domain, f"left@{cls.domain}")
			organisation_people.remove_member(cls.domain, f"gone@{cls.domain}")
		utils.drop_user(left)
		cls.waiting = f"sam@{cls.domain}"
		for email, days in ((cls.waiting, 2), (f"ines@{cls.domain}", 6)):
			cls.insert(
				organisation.INVITE,
				email=email,
				domain=cls.domain,
				invited_by=f"ana@{cls.domain}",
				sent_on=add_days(now_datetime(), -days),
			)

	@classmethod
	def make_the_others(cls):
		for label, name in (
			("none", "Nia Okafor"),
			("first", "Fay Lindqvist"),
			("joiner", "Jo Marsh"),
			("second", "Sol Vega"),
			("switcher", "Wim de Vries"),
			("leaver", "Lea Brandt"),
		):
			cls.person(label, name)
		cls.person("quiet", "Quinn Ahmed", cls.quiet)
		cls.person("quiet2", "Zoe Klein", cls.quiet)

		longest = cls.person(
			"longest", "Maximiliana Wolfeschlegelsteinhausenbergerdorff-Featherstonehaugh", cls.long
		)
		cls.person("longer", "Bartholomew Christopher Montgomery-Cholmondeley the Younger", cls.long)
		with set_user(longest):
			organisation_people.become_admin(cls.long)

		many = cls.person("many", "Milo Hart", cls.crowd)
		with set_user(many):
			organisation_people.become_admin(cls.crowd)
		# Rows are enough for a list, and the whole account 212 times over takes minutes.
		now = now_datetime()
		people = [(f"d2t-crowd-{n}-{cls.token}@example.com", n) for n in range(MANY - 1)]
		frappe.db.bulk_insert(
			"User",
			fields=["name", "email", "username", "full_name", "enabled", "creation", "modified"],
			values=[
				(user, user, f"crowd-{n}-{cls.token}", f"Person {n:03}", 1, LONG_AGO, now)
				for user, n in people
			],
		)
		cls.addClassCleanup(cls.drop_crowd)
		frappe.db.bulk_insert(
			organisation.CONFIRMED,
			fields=["name", "email", "mailbox", "domain", "user", "source", "creation", "modified"],
			values=[
				(*[f"p{n:03}@{cls.crowd}"] * 3, cls.crowd, user, organisation.CODE, now, now)
				for user, n in people
			],
		)

	@classmethod
	def share_one(cls, owner: str, title: str) -> None:
		doc = utils.make_prototype(
			owner, f"d2t-{title.split()[0].lower()}", access=access.DOMAIN, title=title
		)
		cls.addClassCleanup(utils.drop_prototype, doc.name)

	@classmethod
	def make_ten(cls):
		"""Ten people, one admin among them, and somebody who was removed and deleted their account."""
		admin = cls.person("ten", "Tess Moreau", cls.ten)
		for letter in "ABCDEFGH":
			cls.person(f"crew-{letter.lower()}", f"Crew {letter}", cls.ten)
		cls.person("mover", "Moe Petrov", cls.ten)
		old = cls.person("old", "Olga Brandt", cls.ten)
		with set_user(admin):
			organisation_people.become_admin(cls.ten)
			organisation_people.remove_member(cls.ten, f"old@{cls.ten}")
		utils.drop_user(old)
		cls.share_one(admin, "Alderwick rota")

	@classmethod
	def make_shared_inboxes(cls):
		"""One inbox has an account of its own, and another has two. A colleague reads each."""
		admin = cls.person("inboxes", "Ada Quill", cls.inboxes)
		for label, name, also in (
			("ben", "Ben Ocampo", "support+ben"),
			("cy", "Cy Duarte", "press+cy"),
			("support", "Support", ""),
			("press", "Press", ""),
		):
			user = cls.person(label, name, cls.inboxes)
			if also:
				organisation.confirm(user, f"{also}@{cls.inboxes}", organisation.CODE)
		organisation.confirm(cls.person("press2", "Press Two"), f"press+2@{cls.inboxes}", organisation.CODE)
		with set_user(admin):
			organisation_people.become_admin(cls.inboxes)

	@classmethod
	def make_two_organisations(cls):
		"""Dana manages the first and shares with the second, which has an admin of its own."""
		both = cls.person("both", "Dana Whitlock", cls.managed)
		cls.person("iris", "Iris Falk", cls.managed)
		omar = cls.person("omar", "Omar Haddad", cls.shared)
		with set_user(both):
			organisation_people.become_admin(cls.managed)
		with set_user(omar):
			organisation_people.become_admin(cls.shared)
		organisation.confirm(both, f"dana@{cls.shared}", organisation.CODE)
		cls.share_one(omar, "Tidewater map")

	@classmethod
	def make_named_by_github(cls):
		"""GitHub says a work address is theirs, one for Gita and two for Tia. Sketch has no code for any."""
		gita, tia = cls.person("gita", "Gita Bose"), cls.person("tia", "Tia Moss")
		for user, email in (
			(gita, f"gita@{cls.github}"),
			(tia, f"tia@{cls.github}"),
			(tia, f"tia@{cls.domain}"),
		):
			organisation.confirm(user, email, organisation.GITHUB)
		doc = utils.make_prototype(gita, "d2t-gitas-page", files=PAGE, title="Gita's page")
		frappe.db.set_value("Sketch Prototype", doc.name, "is_page", 1)
		cls.addClassCleanup(utils.drop_prototype, doc.name)

	@classmethod
	def drop_crowd(cls):
		frappe.db.delete("User", {"name": ["like", f"d2t-crowd-%-{cls.token}@example.com"]})
		frappe.db.commit()

	@classmethod
	def insert(cls, doctype: str, **values):
		frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)

	@classmethod
	def plant_code(cls, email: str, holder: str = "") -> str:
		"""`issue_code` without the email: the code that works is CODE."""
		frappe.cache.set_value(
			sign_in._key("code", sign_in._slot(email, holder)),
			{"hash": sign_in._hash(email, CODE), "expires": time.time() + 3600},
			expires_in_sec=3600,
		)
		return email

	@classmethod
	def script_setup(cls) -> dict:
		sids = {}
		for key, label in {
			"admin": "ana",
			"member": "lena",
			"gone": "gone",
			"unmanaged": "quiet",
			"longest": "longest",
			"many": "many",
			"ten": "ten",
			"inboxes": "inboxes",
			"both": "both",
			"mover": "mover",
			"named": "gita",
			"twice": "tia",
			**{one: one for one in ("none", "first", "joiner", "second", "switcher", "leaver")},
		}.items():
			sids[key], _csrf = open_session(cls.users[label])
			cls.addClassCleanup(delete_session, sids[key])

		new = cls.plant_code(f"d2t-newcomer-{cls.token}@{cls.domain}")
		cls.addClassCleanup(utils.drop_user, new)
		users = cls.users
		cls.plant_code(cls.taken, users["joiner"])
		cls.plant_code(cls.taken, users["switcher"])
		cls.plant_code(cls.taken)
		return {
			"host": utils.site_host(),
			"port": utils.webserver_port(),
			"sids": sids,
			"code": CODE,
			"shots": cls.shots,
			"domain": cls.domain,
			"name": cls.name,
			"quietDomain": cls.quiet,
			"longDomain": cls.long,
			"names": {
				"invitee": PEOPLE["bob"],
				"other": PEOPLE["kofi"],
				"first": "Fay Lindqvist",
				"leaver": "Lea Brandt",
			},
			"waiting": cls.waiting,
			"lastOfMany": f"Person {MANY - 2:03}",
			"farDown": "Person 080",
			"both": {
				"domain": cls.managed,
				"person": "Iris Falk",
				"otherDomain": cls.shared,
				"otherPerson": "Omar Haddad",
			},
			"ten": {"accountGone": f"old@{cls.ten}"},
			"mover": {
				"email": cls.plant_code(f"moe@{cls.shared}", users["mover"]),
				"oldCard": "Alderwick rota",
				"newCard": "Tidewater map",
			},
			"named": {
				"domain": personal_email.domain_of(cls.plant_code(f"gita@{cls.github}", users["gita"])),
				"username": utils.username_of(users["gita"]),
				"page": "d2t-gitas-page",
			},
			"firstEmail": cls.plant_code(f"fay@{cls.fresh}", users["first"]),
			"newEmail": new,
			"takenEmail": cls.taken,
			"goneEmail": cls.plant_code(f"left@{cls.domain}", users["joiner"]),
			"secondEmail": cls.plant_code(f"sol@{cls.domain}", users["second"]),
		}

	def say(self) -> str:
		return json.dumps({k: v for k, v in self.answer.items() if k != "fits"}, indent=1)[:9000]

	def names(self, rows: list) -> list[str]:
		"""The names in a list's rows, without the avatar's initial."""
		return [next(part for part in row if len(part) > 2) for row in rows]

	# --------------------------------------------------------------- the panel

	def test_the_first_person_starts_it_on_the_account_they_have(self):
		first = self.answer["first"]
		self.assertIn("No admin yet", first["panel"], self.say())
		self.assertIn("Only you so far", first["panel"])
		self.assertEqual(first["panel"].count("Copy join link"), 1, "one button for one link")
		self.assertTrue(first["tab"].endswith("1"), first["tab"])
		self.assertIn("Admin", first["admin"][0])
		self.assertEqual(first["menu"], ["Stop being admin Add another admin first"])
		self.assertEqual(organisation_people.admins(self.fresh), [self.users["first"]])

	def test_a_member_sees_the_list_and_the_link_and_nothing_to_press(self):
		seen = self.answer["member"]
		self.assertEqual(seen["buttons"], ["Close", "Copy join link"], self.say())
		self.assertEqual(seen["lists"], 1, "no Invited and no Removed")
		self.assertTrue(seen["copied"].endswith(f"/join/{self.domain}"), seen["copied"])
		self.assertEqual(
			self.names(seen["rows"]),
			["Ana Rao", "Bob Fischer", "Kofi Mensah", "Lena Novak", "Mei Tanaka", "Tom Becker"],
		)

	def test_an_admin_shares_the_role(self):
		seen = self.answer["admin"]
		self.assertEqual(seen["menu"], ["Make admin", "Remove Kofi Mensah"], self.say())
		self.assertEqual(self.names(seen["made"])[:2], ["Ana Rao", "Kofi Mensah"])
		self.assertEqual(seen["menuOfAdmin"], ["Remove admin", "Remove Kofi Mensah"])

	def test_removing_says_what_they_lose_and_adding_back_undoes_it(self):
		seen = self.answer["admin"]
		for words in (
			"Remove Bob Fischer?",
			f"They'll lose access to everything shared with {self.name}.",
			"Also remove from 2 prototypes they're invited to",
		):
			self.assertIn(words, seen["removeDialog"])
		self.assertTrue(seen["ticked"])
		self.assertNotIn("Bob Fischer", self.names(seen["afterRemoval"]["members"]))
		self.assertEqual(self.names(seen["afterRemoval"]["removed"])[0], "Bob Fischer")
		self.assertIn("Bob Fischer", self.names(seen["afterAddBack"]["members"]))
		self.assertEqual(self.names(seen["afterAddBack"]["removed"]), ["Priya Shah", f"left@{self.domain}"])
		self.assertFalse(
			frappe.db.count(sharing.EDITOR, {"user": self.users["bob"]}), "the invitations stay gone"
		)

	def test_removing_names_the_accounts_that_go_too(self):
		seen = self.answer["inboxes"]
		self.assertIn(
			f"This also removes support@{self.inboxes}, which uses the same mailbox.", seen["one"], self.say()
		)
		self.assertIn("This also removes 2 other accounts that use the same mailbox.", seen["two"])
		self.assertNotIn("This also removes", seen["none"])
		self.assertNotIn("This also removes", self.answer["admin"]["removeDialog"])

	def test_invites_are_listed_and_can_be_cancelled(self):
		seen = self.answer["admin"]
		self.assertEqual(self.names(seen["invited"]), [self.waiting, f"ines@{self.domain}"], self.say())
		self.assertIn("Invited 2 days ago", seen["invited"][0])
		self.assertEqual(self.names(seen["afterCancel"]), [f"ines@{self.domain}"])

	def test_the_field_refuses_another_domain_before_sending(self):
		seen = self.answer["admin"]["anotherDomain"]
		self.assertIn(f"Only @{self.domain} emails can join.", seen["said"])
		self.assertEqual(seen["sends"], 0)

	def test_no_outgoing_email_offers_the_link(self):
		seen = self.answer["admin"]["mailFailed"]
		self.assertIn("Couldn't send the email. Share the join link instead.", seen["said"])
		self.assertEqual(seen["copy"], 1)

	def test_who_got_no_email_is_said(self):
		for words in (
			"Invited 2 people.",
			"Already a member",
			"Already invited",
			"Removed. Add them back instead.",
			"Daily limit reached",
		):
			self.assertIn(words, self.answer["admin"]["mixed"])
		self.assertEqual(
			self.answer["admin"]["focused"], "Invited 2 people.", "where the field had the focus"
		)

	def test_two_hundred_people_come_in_batches_and_the_server_searches(self):
		seen = self.answer["many"]
		batch = organisation_people.BATCH
		self.assertEqual((seen["first"], seen["second"]), (batch, batch * 2), self.say())
		self.assertEqual(seen["said"], f"{batch} of {MANY}")
		self.assertEqual(self.names(seen["found"]), [f"Person {MANY - 2:03}"])
		self.assertEqual(seen["none"], f"Members 0 of {MANY}")
		self.assertEqual(seen["cleared"], batch)
		self.assertEqual(seen["afterChange"], batch * 2, "a change must not take the list back to its start")
		self.assertEqual(self.names(seen["made"]), ["Milo Hart", "Person 080"])

	def test_somebody_in_two_organisations_picks_one(self):
		seen = self.answer["both"]
		first, second, back = seen["first"], seen["second"], seen["back"]
		self.assertEqual(first["picked"], organisation.name_of(self.managed), self.say())
		self.assertIn(self.managed, first["panel"])
		self.assertEqual((self.names(first["rows"]), first["invite"]), (["Dana Whitlock", "Iris Falk"], 1))
		self.assertEqual(
			seen["options"],
			[f"{organisation.name_of(one)} {one}" for one in (self.shared, self.managed)],
		)
		self.assertEqual(second["picked"], organisation.name_of(self.shared))
		self.assertEqual(self.names(second["rows"])[0], "Omar Haddad")
		self.assertEqual((second["invite"], second["menus"]), (0, 0), "no admin there")
		self.assertTrue(second["tab"].endswith(str(len(second["rows"]))), second["tab"])
		self.assertEqual([row.count("Admin") for row in back["rows"]], [1, 1])
		self.assertEqual(organisation_people.admins(self.shared), [self.users["omar"]])

	def test_a_search_outlives_the_list_dropping_under_ten(self):
		seen = self.answer["ten"]
		self.assertEqual((seen["heading"], seen["field"]), ("Members 7 of 9", 1), self.say())
		self.assertEqual(seen["typed"], "Crew")
		self.assertEqual(seen["cleared"], {"field": 0, "rows": 8})

	def test_typing_while_a_change_is_read_loses_neither(self):
		seen = self.answer["ten"]["typedMeanwhile"]
		self.assertEqual(self.names(seen["members"]), ["Crew E"], self.say())
		self.assertEqual(self.names(seen["removed"])[:2], ["Crew D", "Crew C"])

	def test_adding_back_says_whether_they_are_in_or_may_join(self):
		self.assertEqual((self.answer["ten"]["added"], self.answer["ten"]["mayJoin"]), (True, True))

	def test_another_organisation_never_shows_the_old_ones_cards(self):
		self.assertEqual(self.answer["mover"], {"meanwhile": 0, "after": 0}, self.say())

	def test_every_state_fits_its_screen(self):
		for name, seen in self.answer["fits"].items():
			with self.subTest(state=name):
				self.assertEqual(seen, {"slides": False, "out": 0, "inside": True, "page": True})

	# ------------------------------------------------------------ the join link

	def test_signed_out_the_link_signs_somebody_in_and_survives_the_username_step(self):
		seen = self.answer["join"]
		self.assertEqual(seen["login"]["path"], "/login", self.say())
		for words in (f"Join {self.name} on Sketch", f"Use your @{self.domain} email."):
			self.assertIn(words, seen["login"]["text"])
		self.assertEqual(seen["newcomer"], "/organisation")

	def test_another_account_confirms_the_work_email_in_place(self):
		seen = self.answer["join"]
		self.assertIn(f"Join {self.name} on Sketch", seen["outside"]["text"], self.say())
		self.assertIn(f"Confirm your @{self.domain} email.", seen["outside"]["text"])
		self.assertEqual(seen["outside"]["bar"], 0)
		self.assertEqual(seen["joined"], "/organisation")
		self.assertTrue(organisation.includes(self.domain, self.users["second"]))

	def test_an_address_with_its_own_account_can_be_signed_in_with(self):
		seen = self.answer["join"]
		self.assertIn(f"{self.taken} already has an account.", seen["ownAccount"], self.say())
		self.assertEqual(seen["switched"]["path"], "/login")
		self.assertIn(f"Join {self.name} on Sketch", seen["switched"]["text"])
		self.assertEqual(seen["switchedTo"], "/organisation")

	def test_a_member_goes_straight_on(self):
		seen = self.answer["join"]
		self.assertEqual((seen["member"], seen["nothingShared"]), ("/organisation", "/"), self.say())

	def test_a_removed_person_is_told_and_goes_home(self):
		line = f"You were removed from {self.name} Ask an admin to add you back."
		self.assertIn(line, self.answer["join"]["removed"], self.say())
		self.assertIn(line, self.answer["join"]["goneAfterCode"])

	def test_the_address_github_names_is_filled_in_and_a_code_does_the_rest(self):
		seen, email = self.answer["named"], f"gita@{self.github}"
		for place in ("closed", "join", "profile", "share", "panel"):
			with self.subTest(place=place):
				self.assertEqual(seen[place], email)
		self.assertEqual(seen["joinAnother"], "", "it is no address of theirs")
		self.assertTrue(seen["member"])
		self.assertTrue(organisation.includes(self.github, self.users["gita"]))

	def test_with_two_of_them_it_fills_in_the_one_a_join_link_asks_for(self):
		self.assertEqual(self.answer["twice"], {"panel": "", "join": f"tia@{self.domain}"}, self.say())

	def test_signing_out_still_leads_to_the_feed(self):
		self.assertEqual(self.answer["loggedOut"], "/feed")

	def test_no_page_errors(self):
		self.assertEqual(self.answer["errors"], [], self.say())
