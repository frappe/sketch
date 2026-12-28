# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Which organisation a person is in, what proves it, and that one address is never two accounts."""

from unittest.mock import patch

import frappe
from frappe.tests import set_user

from sketch import access, api, organisation, personal_email, provider_sign_in, sign_in, work_email
from sketch.patches.v1_0 import move_is_public_to_access
from sketch.tests import utils
from sketch.tests.test_sign_in import SignInCase


class OrganisationCase(SignInCase):
	def setUp(self):
		super().setUp()
		self.domain = f"acme-{frappe.generate_hash(length=6)}.example"
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"email": ["like", f"%{self.domain}"]})

	def work_address(self, label: str = "me") -> str:
		return f"{label}@{self.domain}"

	def confirm_as(self, user: str, email: str) -> dict:
		frappe.set_user(user)
		work_email.send_code(email)
		return work_email.confirm(email, self.sent[email.lower()])


class TestWorkEmail(OrganisationCase):
	def test_a_code_confirms_it_and_then_that_address_signs_in_to_the_same_account(self):
		user = self.existing_user("work")
		email = self.work_address()

		self.assertEqual(self.confirm_as(user, email.upper()), {"email": email, "domain": self.domain})

		frappe.set_user("Guest")
		frappe.cache.delete_value(sign_in._key("wait", email))
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		self.assertEqual(self.signed_in(), user)
		self.assertFalse(frappe.db.exists("User", email))

	def test_an_address_with_an_account_of_its_own_is_refused_after_the_code(self):
		user, other = self.existing_user("mine"), self.existing_user("theirs")
		frappe.set_user(user)
		work_email.send_code(other)
		self.assert_refused(
			"That email already has its own Sketch account.",
			call=lambda: work_email.confirm(other, self.sent[other]),
		)
		self.assertIsNone(organisation.of(user))

	def test_an_address_somebody_else_confirmed_is_refused(self):
		first, second = self.existing_user("first"), self.existing_user("second")
		email = self.work_address()
		self.confirm_as(first, email)
		frappe.cache.delete_value(sign_in._key("wait", email))
		self.assert_refused(
			"That email already has its own Sketch account.", call=lambda: self.confirm_as(second, email)
		)

	def test_a_personal_address_is_refused_before_a_code_is_sent(self):
		frappe.set_user(self.existing_user("personal"))
		self.assert_refused("Use your work email.", call=lambda: work_email.send_code("someone@gmail.com"))
		self.assertEqual(self.sent, {})

	def test_a_code_is_for_the_person_and_the_purpose_it_was_sent_for(self):
		user, other = self.existing_user("asked"), self.existing_user("took")
		email = self.work_address()
		frappe.set_user(user)
		work_email.send_code(email)
		code = self.sent[email]

		frappe.set_user(other)
		self.assert_refused("That code didn't work", call=lambda: work_email.confirm(email, code))
		frappe.set_user("Guest")
		self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, code))

	def test_a_guest_cannot_ask(self):
		for call in (
			lambda: work_email.send_code("a@b.example"),
			lambda: work_email.confirm("a@b.example", "1"),
		):
			self.assert_refused("Sign in to use Sketch", frappe.PermissionError, call)

	def test_two_addresses_in_one_field_are_refused(self):
		"""The code would go to both, and the first reader would prove the second address."""
		for value in (
			"me@evil.example, boss@acme.example",
			"me@evil.example;boss@acme.example",
			"a@\u017f.example",
		):
			with self.subTest(value=value):
				self.assert_refused(
					"Enter a valid email address", call=lambda value=value: sign_in.send_code(value)
				)


class TestDomain(OrganisationCase):
	def test_an_address_in_the_profile_proves_nothing(self):
		user = self.existing_user("profile")
		frappe.db.set_value("User", user, "email", self.work_address())
		self.assertIsNone(organisation.of(user))
		self.assertFalse(organisation.includes(self.domain, user))

	def test_the_domain_has_to_match_exactly(self):
		user = self.existing_user("exact")
		organisation.confirm(user, self.work_address(), organisation.CODE)
		self.assertTrue(organisation.includes(self.domain, user))
		for near in (
			f"eu.{self.domain}",
			self.domain.split(".", 1)[1],
			f"x{self.domain}",
			f"{self.domain}.x",
			"",
			None,
		):
			with self.subTest(domain=near):
				self.assertFalse(organisation.includes(near, user))

	def test_personal_providers_are_never_an_organisation(self):
		for domain in (
			"gmail.com",
			"googlemail.com",
			"outlook.com",
			"hotmail.co.uk",
			"live.com",
			"yahoo.com",
			"yahoo.co.in",
			"ymail.com",
			"icloud.com",
			"me.com",
			"proton.me",
			"protonmail.com",
			"aol.com",
			"gmx.de",
			"zoho.com",
			"users.noreply.github.com",
		):
			with self.subTest(domain=domain):
				self.assertTrue(personal_email.is_personal(f"a@{domain}"))
		for domain in (
			"frappe.io",
			"acme.example",
			"gmail.com.acme.example",
			"mygmail.com",
			"outlook.acme.example",
		):
			with self.subTest(domain=domain):
				self.assertFalse(personal_email.is_personal(f"a@{domain}"))

	def test_the_audience_stays_when_the_owners_email_changes(self):
		utils.require_runtime()
		owner = self.existing_user("moves")
		organisation.confirm(owner, self.work_address(), organisation.CODE)
		doc = utils.make_prototype(owner, "d2t-org-moves", access=access.DOMAIN)
		self.addCleanup(utils.drop_prototype, doc.name)

		frappe.db.delete(organisation.CONFIRMED, {"user": owner})
		organisation.confirm(owner, f"me@next-{self.domain}", organisation.CODE)
		doc.reload()
		doc.title = "d2t moved"
		doc.save(ignore_permissions=True)
		self.assertEqual(doc.access_domain, self.domain)

	def test_the_level_is_refused_until_the_owner_has_an_organisation(self):
		utils.require_runtime()
		owner = self.existing_user("without")
		doc = utils.make_prototype(owner, "d2t-org-without", access=access.PUBLIC)
		self.addCleanup(utils.drop_prototype, doc.name)
		with set_user(owner):
			self.assertIsNone(api.share_info(doc.slug)["domain"])
			self.assert_refused(
				"Add your work email first.", call=lambda: api.set_access(doc.slug, access.DOMAIN)
			)
			self.assert_refused("Unknown access level", call=lambda: api.set_access(doc.slug, "everyone"))
		self.assertEqual(frappe.db.get_value("Sketch Prototype", doc.name, "access"), access.PUBLIC)

	def test_deleting_the_account_frees_its_addresses(self):
		user = self.existing_user("gone")
		organisation.confirm(user, self.work_address(), organisation.CODE)
		frappe.set_user("Administrator")
		utils.drop_user(user)
		self.assertIsNone(organisation.account_of(self.work_address()))


class TestProvider(OrganisationCase):
	def sign_in(self, info: dict, verified: list[str]) -> str:
		"""Run the callback's last step with core's login replaced, and return the address core was given."""
		given = {}

		def login(data, provider, state):
			given["email"] = data["email"]
			frappe.set_user(data["email"] if frappe.db.exists("User", data["email"]) else "Guest")

		with patch.object(provider_sign_in, "login_oauth_user", side_effect=login):
			provider_sign_in._sign_in("github", provider_sign_in.GITHUB, info, verified, "state")
		return given["email"]

	def test_githubs_other_verified_address_gives_the_organisation(self):
		user = self.existing_user("gh")
		self.sign_in({"email": user, "email_verified": True}, [self.work_address()])
		self.assertTrue(organisation.includes(self.domain, user))

	def test_an_unverified_address_is_never_used(self):
		class Answer:
			def get(self, *args, **kwargs):
				return self

			def json(self):
				return [
					{"email": "Yes@Acme.example", "verified": True},
					{"email": "no@acme.example", "verified": False},
					{"email": "maybe@acme.example", "verified": "true"},
					{"email": "missing@acme.example"},
				]

		with patch.object(provider_sign_in, "get_oauth2_flow") as flow:
			flow.return_value.get_session.return_value = Answer()
			self.assertEqual(provider_sign_in._github_addresses("token"), ["yes@acme.example"])

		user = self.existing_user("unverified")
		for info in (
			{"email": user},
			{"email": user, "email_verified": "true"},
			{"email": user, "email_verified": False},
		):
			with self.subTest(info=info):
				self.sign_in(info, [])
				self.assertIsNone(organisation.of(user))

	def test_a_confirmed_work_address_signs_in_to_its_own_account(self):
		user, email = self.existing_user("linked"), self.work_address()
		organisation.confirm(user, email, organisation.CODE)
		self.assertEqual(self.sign_in({"email": email, "email_verified": True}, []), user)
		self.assertEqual(self.sign_in({"email": email, "email_verified": False}, []), email)

	def test_a_login_core_refused_gives_nobody_an_address(self):
		"""A forged `state`: whoever is signed in already must not get the caller's addresses."""
		victim = self.existing_user("victim")
		frappe.set_user(victim)
		with patch.object(provider_sign_in, "login_oauth_user"):
			provider_sign_in._sign_in(
				"github",
				provider_sign_in.GITHUB,
				{"email": "x@evil.example", "email_verified": True},
				[self.work_address()],
				"s",
			)
		self.assertIsNone(organisation.of(victim))


class TestMigration(OrganisationCase):
	def test_existing_prototypes_keep_who_can_open_them(self):
		"""The column as it was before the patch, on two rows. Run twice, as a retried migrate would."""
		utils.require_runtime()
		owner = self.existing_user("old")
		public = utils.make_prototype(owner, "d2t-org-old-public")
		private = utils.make_prototype(owner, "d2t-org-old-private")
		for doc in (public, private):
			self.addCleanup(utils.drop_prototype, doc.name)

		calls = []
		if frappe.db.has_column("Sketch Prototype", "is_public"):
			frappe.db.sql("update `tabSketch Prototype` set is_public = 1 where name = %s", public.name)
			move_is_public_to_access.execute()
			move_is_public_to_access.execute()
			levels = [
				frappe.db.get_value("Sketch Prototype", doc.name, "access") for doc in (public, private)
			]
			self.assertEqual(levels, [access.PUBLIC, access.INVITED])
		else:
			with patch.object(frappe.db, "sql", side_effect=lambda *a, **k: calls.append(a)):
				move_is_public_to_access.execute()
			self.assertEqual(calls, [])
