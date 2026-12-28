# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Email-code sign-in, Google sign-in, and the username step at /welcome.

Every address and IP is new on each run: the send limits count in Redis for an
hour, and a rerun must not meet the last run's counts.
"""

import time
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from sketch import sharing, sign_in, welcome
from sketch.tests import utils

GOOGLE_KEY = "google"


def fresh_email(label: str) -> str:
	return f"{utils.PREFIX}-{label}-{frappe.generate_hash(length=6)}@example.com"


class SignInCase(IntegrationTestCase):
	"""A Guest request from an IP of its own, with every email captured instead of sent."""

	def setUp(self):
		self.sent = {}
		mail = patch.object(
			sign_in, "_send_email", side_effect=lambda email, code: self.sent.update({email: code})
		)
		mail.start()
		self.addCleanup(mail.stop)

		self.login_manager = MagicMock()
		self._borrow("login_manager", self.login_manager)
		self._borrow("request_ip", f"test-{frappe.generate_hash(length=10)}")
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")

	def _borrow(self, name: str, value) -> None:
		before = getattr(frappe.local, name, None)
		setattr(frappe.local, name, value)
		self.addCleanup(setattr, frappe.local, name, before)

	def new_address(self, label: str) -> str:
		email = fresh_email(label)
		self.addCleanup(self._drop, email)
		return email

	def _drop(self, email: str) -> None:
		frappe.set_user("Administrator")
		utils.drop_user(email)
		frappe.cache.delete_value([sign_in._key(kind, email) for kind in ("code", "tries", "wait")])

	def existing_user(self, label: str) -> str:
		"""An account made before this sign-in, as Desk makes one: no username step."""
		frappe.set_user("Administrator")
		email = utils.make_user(
			f"si-{label}-{frappe.generate_hash(length=6)}", f"si-{label}-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(self._drop, email)
		frappe.set_user("Guest")
		return email

	def signed_in(self) -> str:
		return self.login_manager.login_as.call_args.args[0]

	def assert_refused(self, message: str, exc=frappe.ValidationError, call=None):
		with self.assertRaises(exc) as caught:
			call()
		self.assertIn(message, str(caught.exception))


class TestEmailCode(SignInCase):
	def test_a_new_address_gets_an_account_and_the_username_step(self):
		email = self.new_address("new")
		answer = sign_in.send_code(email.upper())

		self.assertEqual(answer, {"email": email, "resend_in": sign_in.RESEND_SECONDS})
		self.assertRegex(self.sent[email], r"^\d{6}$")

		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.PATH})
		user = frappe.get_doc("User", self.signed_in())
		self.assertEqual(user.email, email)
		self.assertEqual(user.user_type, "Website User")
		self.assertIn("Sketch User", [row.role for row in user.roles])
		self.assertEqual(user.username, email.split("@")[0])
		self.assertEqual(user.get(welcome.FIELD), 1)

	def test_an_existing_account_signs_in_and_goes_home(self):
		email = self.existing_user("old")
		sign_in.send_code(email)

		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.HOME})
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(frappe.db.get_value("User", email, welcome.FIELD), 0)

	def test_a_wrong_code_does_not_work(self):
		email = self.new_address("wrong")
		sign_in.send_code(email)
		wrong = f"{(int(self.sent[email]) + 1) % 10**6:06d}"

		self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, wrong))
		self.login_manager.login_as.assert_not_called()

	def test_a_code_never_sent_does_not_work(self):
		email = self.new_address("unsent")
		self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, "123456"))

	def test_a_code_expires_after_ten_minutes(self):
		email = self.new_address("late")
		sign_in.send_code(email)
		later = time.time() + sign_in.CODE_SECONDS + 1

		with patch("sketch.sign_in.time.time", return_value=later):
			self.assert_refused(
				"That code expired", call=lambda: sign_in.verify_code(email, self.sent[email])
			)

	def test_five_wrong_tries_throw_the_code_away(self):
		email = self.new_address("tries")
		sign_in.send_code(email)
		right = self.sent[email]
		wrong = f"{(int(right) + 1) % 10**6:06d}"

		for _ in range(sign_in.MAX_TRIES):
			self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, wrong))
		self.assert_refused("Too many tries", call=lambda: sign_in.verify_code(email, right))
		self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, right))

	def test_a_code_works_once(self):
		email = self.new_address("once")
		sign_in.send_code(email)
		code = self.sent[email]
		sign_in.verify_code(email, code)

		self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, code))

	def test_a_new_code_replaces_the_old_one(self):
		email = self.new_address("resend")
		sign_in.send_code(email)
		old = self.sent[email]
		frappe.cache.delete_value(sign_in._key("wait", email))
		sign_in.send_code(email)

		if old != self.sent[email]:
			self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, old))
		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.PATH})

	def test_a_resend_waits_thirty_seconds(self):
		email = self.new_address("wait")
		sign_in.send_code(email)

		self.assert_refused(
			"Wait a few seconds", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def test_an_address_gets_five_codes_an_hour(self):
		email = self.new_address("hourly")
		for _ in range(sign_in.SENDS_PER_EMAIL_HOUR):
			frappe.cache.delete_value(sign_in._key("wait", email))
			sign_in.send_code(email)
		frappe.cache.delete_value(sign_in._key("wait", email))

		self.assert_refused(
			"Try again in an hour", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def test_an_ip_gets_twenty_codes_an_hour(self):
		for n in range(sign_in.SENDS_PER_IP_HOUR):
			sign_in.send_code(self.new_address(f"ip{n}"))
		email = self.new_address("ip-over")

		self.assert_refused(
			"Too many codes asked for", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def test_a_bad_address_is_refused(self):
		self.assert_refused("Enter a valid email address", call=lambda: sign_in.send_code("not an email"))

	def test_a_disabled_account_cannot_sign_in(self):
		email = self.existing_user("off")
		frappe.db.set_value("User", email, "enabled", 0)
		sign_in.send_code(email)

		self.assert_refused(
			"can't sign in here", frappe.PermissionError, lambda: sign_in.verify_code(email, self.sent[email])
		)

	def test_administrator_cannot_sign_in_by_code(self):
		email = frappe.db.get_value("User", "Administrator", "email")
		self.addCleanup(
			frappe.cache.delete_value, [sign_in._key(k, email) for k in ("code", "tries", "wait")]
		)
		sign_in.send_code(email)

		self.assert_refused(
			"can't sign in here", frappe.PermissionError, lambda: sign_in.verify_code(email, self.sent[email])
		)


class TestGoogle(SignInCase):
	def google_data(self, email: str) -> dict:
		return {
			"id": frappe.generate_hash(length=12),
			"email": email,
			"verified_email": True,
			"email_verified": True,
			"name": "Grace Hopper",
			"given_name": "Grace",
			"family_name": "Hopper",
			"picture": "https://lh3.googleusercontent.com/a/photo",
		}

	def allow_google_signups(self):
		"""A Google key that allows signups. `login_oauth_user` commits, so the cleanup puts back what was there."""
		frappe.set_user("Administrator")
		if frappe.db.exists("Social Login Key", GOOGLE_KEY):
			before = frappe.db.get_value("Social Login Key", GOOGLE_KEY, "sign_ups")
			self.addCleanup(frappe.db.set_value, "Social Login Key", GOOGLE_KEY, "sign_ups", before)
			frappe.db.set_value("Social Login Key", GOOGLE_KEY, "sign_ups", "Allow")
		else:
			self.addCleanup(
				frappe.delete_doc, "Social Login Key", GOOGLE_KEY, ignore_permissions=True, force=True
			)
			key = frappe.new_doc("Social Login Key")
			key.get_social_login_provider("Google", initialize=True)
			key.enable_social_login = 0
			key.sign_ups = "Allow"
			key.insert(ignore_permissions=True)
		frappe.set_user("Guest")

	def test_a_google_signup_takes_the_email_local_part(self):
		from frappe.utils.oauth import create_oauth_state, login_oauth_user

		self.allow_google_signups()
		email = self.new_address("g.new")
		login_oauth_user(self.google_data(email), provider=GOOGLE_KEY, state=create_oauth_state(None))

		user = frappe.get_doc("User", email)
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(user.username, email.split("@")[0].replace(".", "-"))
		self.assertEqual(user.get(welcome.FIELD), 1)
		self.assertEqual(user.full_name, "Grace Hopper")
		self.assertEqual(welcome.prefill(email)["full_name"], "Grace Hopper")

	def test_google_with_a_github_users_email_lands_in_that_account(self):
		from frappe.utils.oauth import create_oauth_state, login_oauth_user

		frappe.set_user("Administrator")
		email = utils.make_user(
			f"si-gh-{frappe.generate_hash(length=6)}", f"si-gh-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(self._drop, email)
		github = frappe.get_doc("User", email)
		github.set_social_login_userid("github", userid="777", username="octo")
		github.save(ignore_permissions=True)
		username = github.username
		frappe.set_user("Guest")

		login_oauth_user(self.google_data(email), provider=GOOGLE_KEY, state=create_oauth_state(None))

		user = frappe.get_doc("User", email)
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(user.username, username)
		self.assertEqual(user.get(welcome.FIELD), 0)
		self.assertEqual({row.provider for row in user.social_logins} - {"frappe"}, {"github", "google"})


class TestWelcome(IntegrationTestCase):
	def setUp(self):
		self.email = utils.make_user(
			f"si-w-{frappe.generate_hash(length=6)}", f"si-w-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(utils.drop_user, self.email)
		frappe.db.set_value("User", self.email, welcome.FIELD, 1)

	def test_a_github_user_is_offered_their_login(self):
		doc = frappe.get_doc("User", self.email)
		doc.set_social_login_userid("github", userid="888", username="Grace-H")
		doc.save(ignore_permissions=True)

		found = welcome.prefill(self.email)
		self.assertEqual(found["username"], "grace-h")
		self.assertEqual(found["full_name"], doc.full_name)
		self.assertTrue(found["available"])

	def test_an_email_user_is_offered_the_local_part_and_no_name(self):
		found = welcome.prefill(self.email)
		self.assertEqual(found["username"], self.email.split("@")[0])
		self.assertEqual(found["full_name"], "")

	def test_a_taken_username_offers_three_free_ones(self):
		other = utils.make_user(f"si-t-{frappe.generate_hash(length=6)}", "si-taken")
		self.addCleanup(utils.drop_user, other)

		found = welcome.check(self.email, "si-taken", "Grace Hopper")
		self.assertFalse(found["available"])
		self.assertEqual(found["message"], "si-taken is taken")
		self.assertEqual(len(found["suggestions"]), 3)
		for one in found["suggestions"]:
			self.assertTrue(welcome.check(self.email, one)["available"], one)

	def test_an_invalid_username_says_the_rule(self):
		found = welcome.check(self.email, "1x")
		self.assertFalse(found["available"])
		self.assertIn("starting with a letter", found["message"])
		self.assertGreaterEqual(len(found["suggestions"]), 2)

	def test_their_own_placeholder_is_available(self):
		username = frappe.db.get_value("User", self.email, "username")
		self.assertTrue(welcome.check(self.email, username)["available"])

	def test_finishing_saves_and_then_the_username_is_fixed(self):
		picked = f"si-p-{frappe.generate_hash(length=6)}"
		self.assertEqual(
			welcome.finish(self.email, picked.upper(), " Grace Hopper ", ""), {"redirect": welcome.HOME}
		)

		row = frappe.db.get_value("User", self.email, ["username", "full_name", welcome.FIELD], as_dict=True)
		self.assertEqual((row.username, row.full_name, row[welcome.FIELD]), (picked, "Grace Hopper", 0))
		self.assertFalse(welcome.pending(self.email))

		doc = frappe.get_doc("User", self.email)
		doc.username = "si-changed-later"
		with self.assertRaises(frappe.ValidationError):
			doc.save(ignore_permissions=True)

	def test_finishing_twice_changes_nothing(self):
		picked = f"si-p-{frappe.generate_hash(length=6)}"
		welcome.finish(self.email, picked, "Grace", "")

		self.assertEqual(welcome.finish(self.email, "si-other-name", "Other", ""), {"redirect": welcome.HOME})
		self.assertEqual(frappe.db.get_value("User", self.email, "username"), picked)

	def test_finishing_refuses_a_taken_name_and_an_empty_name(self):
		other = utils.make_user(f"si-t-{frappe.generate_hash(length=6)}", "si-taken")
		self.addCleanup(utils.drop_user, other)

		with self.assertRaises(frappe.ValidationError):
			welcome.finish(self.email, "si-taken", "Grace", "")
		with self.assertRaises(frappe.ValidationError):
			welcome.finish(self.email, f"si-p-{frappe.generate_hash(length=6)}", "  ", "")
		self.assertTrue(welcome.pending(self.email))

	def test_finishing_keeps_the_photo_or_none_and_nothing_else(self):
		frappe.db.set_value("User", self.email, "user_image", "https://avatars.githubusercontent.com/u/1")

		with self.assertRaises(frappe.ValidationError):
			welcome.finish(
				self.email, f"si-p-{frappe.generate_hash(length=6)}", "Grace", "https://elsewhere/x.png"
			)
		welcome.finish(
			self.email,
			f"si-p-{frappe.generate_hash(length=6)}",
			"Grace",
			"https://avatars.githubusercontent.com/u/1",
		)
		self.assertEqual(
			frappe.db.get_value("User", self.email, "user_image"), "https://avatars.githubusercontent.com/u/1"
		)

	def test_the_username_cannot_change_once_they_have_prototypes(self):
		utils.make_prototype(self.email, "si-first")

		with self.assertRaises(frappe.ValidationError):
			welcome.finish(self.email, f"si-p-{frappe.generate_hash(length=6)}", "Grace", "")
		current = frappe.db.get_value("User", self.email, "username")
		self.assertEqual(welcome.finish(self.email, current, "Grace", ""), {"redirect": welcome.HOME})

	def test_someone_at_the_step_cannot_be_found_or_invited(self):
		username = frappe.db.get_value("User", self.email, "username")
		self.assertIsNone(sharing.find_user(username))

		frappe.db.set_value("User", self.email, welcome.FIELD, 0)
		self.assertEqual(sharing.find_user(username), self.email)

	def test_a_desk_made_user_never_sees_the_step(self):
		self.assertEqual(frappe.session.user, "Administrator")
		other = utils.make_user(
			f"si-d-{frappe.generate_hash(length=6)}", f"si-d-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(utils.drop_user, other)
		self.assertFalse(welcome.pending(other))


class TestWelcomePages(IntegrationTestCase):
	"""The live server sends a new account to /welcome, and everyone else away from it."""

	def setUp(self):
		from sketch.tests.test_mcp_token_only import open_session

		utils.require_webserver()
		self.email = utils.make_user(
			f"si-web-{frappe.generate_hash(length=6)}", f"si-web-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(utils.drop_user, self.email)
		self.sid = open_session(self.email)

	def get(self, path: str):
		return utils.request("GET", path, cookies={"sid": self.sid})

	def set_pending(self, value: int) -> None:
		frappe.db.set_value("User", self.email, welcome.FIELD, value)
		frappe.db.commit()

	def test_a_new_account_is_held_at_welcome(self):
		self.set_pending(1)
		for path in ("/", "/settings", "/feed"):
			with self.subTest(path=path):
				response = self.get(path)
				self.assertEqual(response.status_code, 302)
				self.assertTrue(response.headers["Location"].endswith(welcome.PATH))
		self.assertEqual(self.get(welcome.PATH).status_code, 200)

	def test_a_new_account_is_held_at_welcome_from_a_viewer(self):
		self.set_pending(1)
		doc = utils.make_prototype(self.email, "si-view", is_public=True)
		self.addCleanup(utils.drop_prototype, doc.name)

		response = self.get(f"/u/{utils.username_of(self.email)}/si-view")
		self.assertEqual(response.status_code, 302)
		self.assertEqual(response.headers["Location"], welcome.PATH)

	def test_anyone_else_is_sent_home_from_welcome(self):
		response = self.get(welcome.PATH)
		self.assertEqual(response.status_code, 302)
		self.assertTrue(response.headers["Location"].endswith(welcome.HOME))
		self.assertEqual(self.get("/").status_code, 200)


class TestInstall(IntegrationTestCase):
	def test_existing_accounts_never_see_the_step(self):
		self.assertTrue(frappe.db.has_column("User", welcome.FIELD))
		self.assertEqual(frappe.get_meta("User").get_field(welcome.FIELD).default, "0")
