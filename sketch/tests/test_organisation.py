# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Which organisation a person is in, what proves it, and that one address is never two accounts."""

from unittest.mock import MagicMock, patch

import frappe
from frappe.handler import execute_cmd
from frappe.tests import set_user
from frappe.utils.oauth import create_oauth_state

from sketch import access, api, github_sign_in, organisation, personal_email, sign_in, work_email
from sketch.patches.v1_0 import move_is_public_to_access
from sketch.tests import utils
from sketch.tests.test_sign_in import GITHUB_CALLBACK, SignInCase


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
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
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
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
		self.assert_refused(
			"That email already has its own Sketch account.", call=lambda: self.confirm_as(second, email)
		)

	def test_a_personal_address_is_refused_before_a_code_is_sent(self):
		frappe.set_user(self.existing_user("personal"))
		self.assert_refused(
			"Use your work email. A personal address doesn't belong to an organisation.",
			call=lambda: work_email.send_code("someone@gmail.com"),
		)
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
			"dr.com",
			"techie.com",
			"accountant.com",
			"myself.com",
			"iname.com",
			"simplelogin.co",
			"slmail.me",
			"anonaddy.me",
			"mailinator.com",
			"yopmail.com",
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

	def test_a_provider_added_to_the_list_later_stops_being_an_organisation(self):
		user, colleague = self.existing_user("before"), self.existing_user("colleague")
		organisation.confirm(user, self.work_address(), organisation.CODE)
		organisation.confirm(colleague, self.work_address("colleague"), organisation.CODE)
		self.assertTrue(organisation.includes(self.domain, colleague))

		with patch.object(personal_email, "_DOMAINS", personal_email._DOMAINS | {self.domain}):
			self.assertIsNone(organisation.of(user))
			self.assertFalse(organisation.includes(self.domain, colleague))
			self.assertIsNone(organisation.account_of(self.work_address()))
			self.assertEqual(organisation.addresses(user), {self.work_address()}, "its invites still open")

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

	def test_the_session_counts_what_is_shared_with_the_organisation(self):
		"""The top bar leads to the organisation screen by this number, the person's own included."""
		utils.require_runtime()
		owner, colleague, outside = (self.existing_user(who) for who in ("shares", "reads", "outside"))
		organisation.confirm(owner, self.work_address("owner"), organisation.CODE)
		organisation.confirm(colleague, self.work_address("colleague"), organisation.CODE)

		def totals() -> list[int]:
			found = []
			for user in (owner, colleague, outside):
				with set_user(user):
					found.append(api.get_session()["organisation_total"])
			return found

		private = utils.make_prototype(owner, "d2t-org-private")
		self.addCleanup(utils.drop_prototype, private.name)
		self.assertEqual(totals(), [0, 0, 0])

		shared = utils.make_prototype(owner, "d2t-org-shared", access=access.DOMAIN)
		self.addCleanup(utils.drop_prototype, shared.name)
		self.assertEqual(totals(), [1, 1, 0])

	def test_deleting_the_account_frees_its_addresses(self):
		user = self.existing_user("gone")
		organisation.confirm(user, self.work_address(), organisation.CODE)
		frappe.set_user("Administrator")
		utils.drop_user(user)
		self.assertIsNone(organisation.account_of(self.work_address()))


class TestProvider(OrganisationCase):
	"""The last step of GitHub's callback, with core's login replaced."""

	def sign_in(self, info: dict, others: list[str] | None = None, account: str | None = None) -> str:
		"""Return the address core was given."""
		given = {}

		def login(data, provider, state):
			given["email"] = data["email"]
			frappe.set_user(data["email"] if frappe.db.exists("User", data["email"]) else "Guest")

		with patch("frappe.utils.oauth.login_oauth_user", side_effect=login):
			github_sign_in.finish(info, "state", account=account, others=others)
		return given["email"]

	def test_an_address_not_marked_verified_is_never_used(self):
		user = self.existing_user("unverified")
		for info in (
			{"email": user},
			{"email": user, "email_verified": "true"},
			{"email": user, "email_verified": False},
		):
			with self.subTest(info=info):
				self.sign_in(info, [self.work_address()], account=user)
				self.assertIsNone(organisation.of(user))

	def test_an_address_somebody_confirmed_as_their_work_email_does_not_open_their_account(self):
		"""GitHub may still have it for the person who had that mailbox before them."""
		user, email = self.existing_user("linked"), self.work_address()
		organisation.confirm(user, email, organisation.CODE)
		for verified in (True, False):
			with self.subTest(verified=verified):
				self.assertEqual(self.sign_in({"email": email, "email_verified": verified}), email)
		self.assertEqual(organisation.account_of(email), user, "a code to it does")

	def test_an_address_that_only_looks_like_somebody_elses_is_refused(self):
		"""An address that is only nearly theirs is somebody else's."""
		user = self.existing_user("alike")
		self.assertTrue(frappe.db.exists("User", {"email": user.replace("e", "\u00e9")}))
		for address in (
			user.replace("example", "\u00e9xample"),
			user.replace("s", "\u017f"),
			f"{user}\x01",
			f"{user} ",
		):
			for verified in (True, False):
				with self.subTest(address=address, verified=verified):
					self.assert_refused(
						"This account can't sign in here.",
						frappe.PermissionError,
						lambda address=address, verified=verified: self.sign_in(
							{"email": address, "email_verified": verified}
						),
					)
					self.assertEqual(frappe.session.user, "Guest")
					self.assertEqual(organisation.of(user), None)

	def test_a_provider_never_opens_administrator(self):
		"""The same as an email code."""
		email = frappe.db.get_value("User", "Administrator", "email")
		self.assert_refused(
			"This account can't sign in here.",
			frappe.PermissionError,
			lambda: self.sign_in({"email": email, "email_verified": True}),
		)

	def test_such_an_address_is_never_anybodys(self):
		user, other = self.existing_user("alike"), self.existing_user("asks")
		email = self.work_address("me")
		organisation.confirm(user, email, organisation.CODE)
		for real in (user, email):
			for address in (real.replace("e", "\u00e9"), f"{real} ", f"{real}\x01", f"\x01{real}"):
				with self.subTest(address=address):
					self.assertIsNone(organisation.account_of(address))
					self.assertFalse(organisation.confirm(other, address, organisation.CODE))
		self.assertIsNone(organisation.of(other))

	def test_a_known_account_signs_in_whatever_its_address_is_now(self):
		"""GitHub's id names the account, so the address is not looked up. It is not kept either."""
		known = self.existing_user("known")
		address = f"me@\u00e9{self.domain}"
		self.assertEqual(self.sign_in({"email": address, "email_verified": True}, account=known), known)
		self.assertIsNone(organisation.of(known))

	def test_a_known_account_beats_a_confirmed_address(self):
		known, other, email = self.existing_user("known"), self.existing_user("other"), self.work_address()
		organisation.confirm(other, email, organisation.CODE)
		self.assertEqual(self.sign_in({"email": email, "email_verified": True}, account=known), known)
		self.assertFalse(organisation.includes(self.domain, known))
		self.assertTrue(organisation.includes(self.domain, other))


class TestGithub(OrganisationCase):
	"""GitHub's own callback URL, dispatched the way a request is. Only GitHub's answers are made up."""

	def github_sign_in(self, github_id: int, addresses: list[dict], state: str | None = None) -> None:
		"""Come back from GitHub as `github_id`, with `addresses` as its list."""
		session = MagicMock()
		session.get.side_effect = lambda url, **kwargs: MagicMock(
			json=lambda: {
				"user": {"id": github_id, "login": "octo", "name": "Octo"},
				"/user/emails": addresses,
			}[url]
		)
		flow = MagicMock()

		def exchange(data, decoder):
			self.assertEqual(decoder(b"access_token=gh-token&scope=user%3Aemail")["access_token"], "gh-token")
			return session

		flow.get_auth_session.side_effect = exchange
		flow.get_session.side_effect = lambda token: self.github_with(token, session)

		self.login_manager.login_as.side_effect = frappe.set_user
		self._borrow("response", frappe._dict())
		self._borrow("request", MagicMock(method="GET", host="sketch.example"))
		self._borrow("form_dict", frappe._dict(code="code", state=state or create_oauth_state(None)))
		with patch("frappe.utils.oauth.get_oauth2_flow", return_value=flow):
			execute_cmd(GITHUB_CALLBACK)

	def github_with(self, token: str, session: MagicMock) -> MagicMock:
		self.assertEqual(token, "gh-token")
		return session

	def account(self, label: str, github_id: int) -> str:
		user = self.existing_user(label)
		with set_user("Administrator"):
			doc = frappe.get_doc("User", user)
			doc.set_social_login_userid("github", userid=github_id, username="octo")
			doc.save(ignore_permissions=True)
		return user

	def new_id(self) -> int:
		return int(frappe.generate_hash(length=10), 16)

	def test_a_look_alike_address_never_opens_the_real_account(self):
		"""The whole callback, with core's own login."""
		user, github_id = self.existing_user("real"), self.new_id()
		self.assert_refused(
			"This account can't sign in here.",
			frappe.PermissionError,
			lambda: self.github_sign_in(
				github_id,
				[{"email": user.replace("example", "\u00e9xample"), "primary": True, "verified": True}],
			),
		)
		self.assertEqual(frappe.session.user, "Guest")
		self.assertFalse(frappe.db.exists("User Social Login", {"userid": str(github_id)}))

	def test_the_other_verified_address_is_offered_and_gives_no_organisation(self):
		github_id = self.new_id()
		user = self.account("gh", github_id)
		self.github_sign_in(
			github_id,
			[
				{"email": user, "primary": True, "verified": True},
				{"email": self.work_address("Me"), "primary": False, "verified": True},
			],
		)
		self.assertEqual(frappe.session.user, user)
		self.assertFalse(organisation.includes(self.domain, user))
		with set_user(user):
			session = api.get_session()
		self.assertIsNone(session["organisation"])
		self.assertIn(self.work_address(), session["unproved_emails"])

		self.assertEqual(
			self.confirm_as(user, self.work_address()), {"email": self.work_address(), "domain": self.domain}
		)
		self.assertNotIn(self.work_address(), organisation.unproved(user))

	def test_a_personal_address_is_never_offered(self):
		github_id = self.new_id()
		user, personal = self.account("personal", github_id), f"{frappe.generate_hash(length=10)}@gmail.com"
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"name": personal})
		self.github_sign_in(
			github_id,
			[
				{"email": user, "primary": True, "verified": True},
				{"email": personal, "verified": True},
				{"email": "1+octo@users.noreply.github.com", "verified": True},
			],
		)
		self.addCleanup(organisation.forget, user)
		self.assertIn(personal, organisation.addresses(user))
		self.assertEqual(organisation.unproved(user), [user])

	def test_the_account_known_by_its_id_gets_the_address(self):
		"""The email on GitHub is new to Sketch: the id finds the account, and the address is kept on it."""
		github_id = self.new_id()
		user = self.account("byid", github_id)
		self.github_sign_in(github_id, [{"email": self.work_address(), "primary": True, "verified": True}])
		self.assertEqual(frappe.session.user, user)
		self.assertEqual(organisation.unproved(user), [self.work_address()])
		self.assertFalse(frappe.db.exists("User", {"email": self.work_address()}))

	def test_only_the_id_is_not_proof_of_the_accounts_own_address(self):
		"""The account's own address is not among GitHub's, so GitHub has proved nothing about it."""
		github_id = self.new_id()
		user = self.account("own", github_id)
		moved = self.new_address("moved")
		self.github_sign_in(github_id, [{"email": moved, "primary": True, "verified": True}])
		self.assertEqual(frappe.session.user, user)
		self.assertFalse(frappe.db.exists(organisation.CONFIRMED, user))

	def test_an_unverified_address_is_never_used(self):
		github_id = self.new_id()
		user = self.account("unv", github_id)
		self.github_sign_in(
			github_id,
			[
				{"email": user, "primary": True, "verified": True},
				{"email": self.work_address("no"), "verified": False},
				{"email": self.work_address("maybe"), "verified": "true"},
				{"email": self.work_address("missing")},
			],
		)
		self.assertEqual(frappe.session.user, user)
		self.assertEqual(organisation.unproved(user), [user])

	def test_a_forged_state_gives_nobody_an_address(self):
		"""Whoever is signed in already must not get the caller's addresses."""
		victim = self.existing_user("victim")
		frappe.set_user(victim)
		self.github_sign_in(
			self.new_id(),
			[{"email": self.work_address(), "primary": True, "verified": True}],
			state="forged",
		)
		self.assertEqual(frappe.session.user, victim)
		self.assertFalse(frappe.db.exists(organisation.CONFIRMED, self.work_address()))

	def test_sign_in_goes_on_when_the_addresses_cannot_be_read(self):
		github_id = self.new_id()
		user = self.account("down", github_id)
		with patch.object(self, "github_with", side_effect=ConnectionError):
			self.github_sign_in(github_id, [{"email": user, "primary": True, "verified": True}])
		self.assertEqual(frappe.session.user, user)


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
