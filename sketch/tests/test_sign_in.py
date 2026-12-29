# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Email-code sign-in, GitHub and Google sign-in, and the username step at /welcome.

Every address and IP is new on each run: the send limits count in Redis for an
hour, and a rerun must not meet the last run's counts.
"""

import email
import email.policy
import html
import json
import re
import struct
import time
from unittest.mock import MagicMock, patch
from urllib.parse import unquote

import frappe
from frappe.tests import IntegrationTestCase

from sketch import comments, organisation, prototype, sharing, sign_in, viewer_api, welcome
from sketch.tests import utils
from sketch.tests.test_comments import ANCHOR

GOOGLE_KEY = "google"
GITHUB_CALLBACK = "frappe.integrations.oauth2_logins.login_via_github"


def fresh_email(label: str) -> str:
	return f"{utils.PREFIX}-{label}-{frappe.generate_hash(length=6)}@example.com"


class SignInCase(IntegrationTestCase):
	"""A Guest request from an IP of its own, with every email captured instead of sent."""

	def setUp(self):
		self.sent = {}
		mail = patch.object(
			sign_in, "_send_email", side_effect=lambda email, code, words: self.sent.update({email: code})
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
		frappe.cache.delete_value([sign_in._key(kind, email) for kind in ("code", "tries")])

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
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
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
			frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
			sign_in.send_code(email)
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))

		self.assert_refused(
			"Try again in an hour", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def from_elsewhere(self) -> None:
		"""The next request comes from another connection."""
		frappe.local.request_ip = f"test-{frappe.generate_hash(length=10)}"

	def test_what_somebody_else_asks_for_leaves_a_person_their_own_codes(self):
		email = self.new_address("shared")
		for _ in range(sign_in.SENDS_PER_EMAIL_HOUR):
			frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
			sign_in.send_code(email)
		self.assertRaises(frappe.RateLimitExceededError, sign_in.send_code, email)

		self.from_elsewhere()
		sign_in.send_code(email)
		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.PATH})

	def test_an_address_has_a_ceiling_whoever_asks(self):
		email = self.new_address("ceiling")
		for _ in range(sign_in.SENDS_PER_EMAIL_HOUR_ANYWHERE):
			self.from_elsewhere()
			sign_in.send_code(email)
		self.from_elsewhere()
		self.assert_refused(
			"Try again in an hour", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def test_more_codes_never_mean_more_guesses(self):
		"""25 an hour for an address, from anywhere, as when it could get five codes of five tries."""
		email = self.new_address("guesses")
		refused = 0
		for _ in range(sign_in.SENDS_PER_EMAIL_HOUR_ANYWHERE):
			self.from_elsewhere()
			sign_in.send_code(email)
			wrong = f"{(int(self.sent[email]) + 1) % 10**6:06d}"
			for _ in range(sign_in.MAX_TRIES):
				try:
					sign_in.verify_code(email, wrong)
				except frappe.RateLimitExceededError:
					refused += 1
				except frappe.ValidationError:
					pass
		tried = sign_in.SENDS_PER_EMAIL_HOUR_ANYWHERE * sign_in.MAX_TRIES - refused
		self.assertEqual(tried, 25)
		self.assertRaises(frappe.RateLimitExceededError, sign_in.verify_code, email, self.sent[email])

	def test_one_connection_cannot_use_up_an_addresss_guesses(self):
		email = self.new_address("spent")
		for _ in range(sign_in.SENDS_PER_EMAIL_HOUR):
			frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
			sign_in.send_code(email)
			wrong = f"{(int(self.sent[email]) + 1) % 10**6:06d}"
			for _ in range(sign_in.MAX_TRIES):
				self.assertRaises(
					(frappe.ValidationError, frappe.RateLimitExceededError), sign_in.verify_code, email, wrong
				)

		self.from_elsewhere()
		sign_in.send_code(email)
		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.PATH})

	def test_an_ip_gets_a_hundred_codes_an_hour(self):
		for n in range(100):
			sign_in.send_code(self.new_address(f"ip{n}"))
		email = self.new_address("ip-over")

		self.assert_refused(
			"Too many codes asked for", frappe.RateLimitExceededError, lambda: sign_in.send_code(email)
		)

	def test_an_ip_gets_three_hundred_tries_an_hour(self):
		email = self.new_address("tries")
		for _ in range(300):
			self.assert_refused("That code didn't work", call=lambda: sign_in.verify_code(email, "000000"))

		self.assert_refused(
			"Too many tries. Wait a while",
			frappe.RateLimitExceededError,
			lambda: sign_in.verify_code(email, "000000"),
		)

	def test_a_bad_address_is_refused(self):
		self.assert_refused("Enter a valid email address", call=lambda: sign_in.send_code("not an email"))

	def test_only_one_plain_address_is_taken(self):
		"""MariaDB matches look-alike letters, so a code sent to one would open the real person's account."""
		for address in (
			"per\u017fon@example.com",
			"person@m\u0130t.example.com",
			"a@example.com, b@example.com",
			"a@example.com\nb@example.com",
			"Ada <ada@example.com>",
		):
			with self.subTest(address=address):
				self.assert_refused("Enter a valid email address", call=lambda: sign_in.send_code(address))

	def test_a_disabled_account_cannot_sign_in(self):
		email = self.existing_user("off")
		frappe.db.set_value("User", email, "enabled", 0)
		sign_in.send_code(email)

		self.assert_refused(
			"can't sign in here", frappe.PermissionError, lambda: sign_in.verify_code(email, self.sent[email])
		)

	def test_an_account_with_a_second_step_does_not_skip_it(self):
		email = self.existing_user("2fa")
		sign_in.send_code(email)
		with patch("sketch.sign_in.should_run_2fa", return_value=True) as asked:
			self.assert_refused(
				"needs a second step",
				frappe.PermissionError,
				lambda: sign_in.verify_code(email, self.sent[email]),
			)
		asked.assert_called_once_with(email)
		self.login_manager.login_as.assert_not_called()

	def test_a_new_address_does_not_skip_a_second_step_everybody_needs(self):
		email = self.new_address("new2fa")
		settings, role = ("System Settings", "enable_two_factor_auth"), ("Role", "All", "two_factor_auth")
		self.addCleanup(frappe.db.set_single_value, *settings, frappe.db.get_single_value(*settings))
		self.addCleanup(frappe.db.set_value, *role, frappe.db.get_value(*role))
		frappe.db.set_single_value(*settings, 1)
		frappe.db.set_value(*role, 1)
		sign_in.send_code(email)
		self.assert_refused(
			"needs a second step",
			frappe.PermissionError,
			lambda: sign_in.verify_code(email, self.sent[email]),
		)
		self.login_manager.login_as.assert_not_called()
		self.assertIsNone(organisation.of(email))

	def test_administrator_cannot_sign_in_by_code(self):
		email = frappe.db.get_value("User", "Administrator", "email")
		self.addCleanup(frappe.cache.delete_value, [sign_in._key(k, email) for k in ("code", "tries")])
		sign_in.send_code(email)

		self.assert_refused(
			"can't sign in here", frappe.PermissionError, lambda: sign_in.verify_code(email, self.sent[email])
		)

	def test_a_github_users_email_lands_in_that_account(self):
		"""One person, one account: the code finds the account GitHub made, and changes nothing on it."""
		email = self.existing_user("gh")
		frappe.set_user("Administrator")
		github = frappe.get_doc("User", email)
		github.set_social_login_userid("github", userid="777", username="octo")
		github.save(ignore_permissions=True)
		frappe.set_user("Guest")
		sign_in.send_code(email.upper())

		self.assertEqual(sign_in.verify_code(email, self.sent[email]), {"redirect": welcome.HOME})
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(frappe.db.count("User", {"email": email}), 1)
		user = frappe.get_doc("User", email)
		self.assertEqual(user.username, github.username)
		self.assertEqual({row.provider for row in user.social_logins} - {"frappe"}, {"github"})


class TestCodeEmail(IntegrationTestCase):
	"""The page says "We sent a code" only when one went out."""

	def setUp(self):
		self.email = fresh_email("mail")
		self.addCleanup(
			frappe.cache.delete_value,
			[
				*(sign_in._key(kind, self.email) for kind in ("code", "tries")),
				sign_in._key("wait", sign_in._from_here(self.email)),
			],
		)
		before = getattr(frappe.local, "request_ip", None)
		frappe.local.request_ip = f"test-{frappe.generate_hash(length=10)}"
		self.addCleanup(setattr, frappe.local, "request_ip", before)

	def test_a_mail_server_that_fails_says_so_and_is_not_retried(self):
		queue = "frappe.email.doctype.email_queue.email_queue.EmailQueue.send"
		with patch(queue, side_effect=OSError("connection refused")):
			with self.assertRaises(frappe.ValidationError) as caught:
				sign_in.send_code(self.email)

		self.assertIn("Sketch can't send email right now", str(caught.exception))
		row = frappe.get_all("Email Queue Recipient", {"recipient": self.email}, pluck="parent")[0]
		self.addCleanup(frappe.delete_doc, "Email Queue", row, force=True)
		self.assertEqual(
			frappe.db.get_value("Email Queue", row, "status"), "Error", "the queue must not retry it"
		)
		self.assertIsNone(frappe.cache.get_value(sign_in._key("code", self.email)))
		# They can try again at once: no email went out, so there is nothing to wait for.
		self.assertIsNone(
			frappe.cache.get(frappe.cache.make_key(sign_in._key("wait", sign_in._from_here(self.email))))
		)

	def email_for(self, holder: str = "") -> tuple[str, str, str]:
		"""(code, html, text) of the email a code goes out in, as a mail server gets it."""
		sent = []

		def send(queue, *args, **kwargs):
			sent.append(queue.message)
			queue.update_status("Sent")

		with patch("frappe.email.doctype.email_queue.email_queue.EmailQueue.send", send):
			sign_in.issue_code(self.email, holder)
		row = frappe.get_all("Email Queue Recipient", {"recipient": self.email}, pluck="parent")[0]
		self.addCleanup(frappe.delete_doc, "Email Queue", row, force=True)
		message = email.message_from_string(sent[0], policy=email.policy.default)
		code = re.match(r"(\d{6}) is your Sketch code$", message["Subject"]).group(1)
		bodies = {
			part.get_content_type(): part.get_content() for part in message.walk() if not part.is_multipart()
		}
		self.assertEqual(set(bodies), {"text/html", "text/plain"})
		return code, bodies["text/html"], bodies["text/plain"]

	def test_each_email_says_what_its_code_is_for(self):
		cases = {
			"": (
				"Your Sketch code",
				"Enter it to sign in. It works for 10 minutes.",
				"Didn't ask for a code? Ignore this email. Nobody can sign in without it.",
			),
			"Administrator": (
				"Confirm your work email",
				"Enter it in Sketch. It works for 10 minutes.",
				"Didn't ask for this? Ignore this email. Nothing changes on any account.",
			),
		}
		for holder, words in cases.items():
			with self.subTest(holder=holder):
				frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(self.email)))
				code, page, text = self.email_for(holder)
				for sentence in words:
					self.assertIn(sentence, html.unescape(page))
					self.assertIn(sentence, text)
				self.assertIn(code, text.splitlines(), "a line of its own")

	def test_a_double_click_takes_the_whole_code(self):
		"""One run of digits, with nothing inside it and nothing beside it in its element."""
		code, page, _text = self.email_for()
		self.assertEqual(page.count(code), 1)
		self.assertRegex(page, rf"<span[^>]*>{code}</span>")

	def test_the_email_is_the_template_and_nothing_frappe_adds(self):
		_code, page, text = self.email_for()
		self.assertEqual(page.count("<html"), 1)
		self.assertIn("prefers-color-scheme: dark", page)
		self.assertNotIn("nsubscribe", page + text)
		images = re.findall(r'<img[^>]*src="([^"]*)"', page)
		self.assertEqual(
			images, [prototype.site_url() + sign_in.LOGO], "the logo alone, and no tracking picture"
		)
		self.assertTrue(images[0].startswith("http"))
		path = frappe.get_app_path("sketch", "public", *sign_in.LOGO.split("/")[3:])
		with open(path, "rb") as logo:
			head = logo.read(24)
		self.assertEqual((head[:8], struct.unpack(">II", head[16:24])), (b"\x89PNG\r\n\x1a\n", (96, 96)))

	def test_the_code_leaves_the_queue_once_sent(self):
		self.assertTrue(self.redacts())

	def redacts(self) -> bool:
		with patch.object(frappe, "sendmail", wraps=frappe.sendmail) as sendmail:
			self.email_for()
		return sendmail.call_args.kwargs["redact_message_after_send"]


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


class TestGithubAccountId(SignInCase):
	"""GitHub's own callback URL, dispatched the way a request is. Only GitHub's answers are made up."""

	def setUp(self):
		super().setUp()
		self.github_id = int(frappe.generate_hash(length=10), 16)
		signups = patch(
			"frappe.integrations.doctype.social_login_key.social_login_key.provider_allows_signup",
			return_value=True,
		)
		signups.start()
		self.addCleanup(signups.stop)

	def github_sign_in(
		self, email, login="octo", verified=True, public_email=False, state=None, next_page=None
	):
		"""Come back from GitHub as this test's GitHub account. The response is left in `self.response`."""
		from frappe.handler import execute_cmd
		from frappe.utils.oauth import create_oauth_state

		answers = {
			"user": {
				"id": self.github_id,
				"login": login,
				"name": "Octo Cat",
				"email": email if public_email else None,
			},
			"/user/emails": [
				{"email": "spare@example.com", "primary": False, "verified": True},
				{"email": email, "primary": True, "verified": verified},
			],
		}
		session = MagicMock()
		session.get.side_effect = lambda url, **kwargs: MagicMock(json=lambda: answers[url])
		flow = MagicMock()
		flow.get_auth_session.return_value = session

		self.response = frappe._dict()
		self.login_manager.reset_mock()
		self._borrow("response", self.response)
		self._borrow("request", MagicMock(method="GET"))
		self._borrow("form_dict", frappe._dict(code="code", state=state or create_oauth_state(next_page)))
		with patch("frappe.utils.oauth.get_oauth2_flow", return_value=flow):
			execute_cmd(GITHUB_CALLBACK)

	def account(self, label: str, github_id: int | None = None, **values) -> str:
		"""An account, holding this GitHub id when one is given."""
		email = self.existing_user(label)
		frappe.set_user("Administrator")
		if github_id:
			doc = frappe.get_doc("User", email)
			doc.set_social_login_userid("github", userid=github_id, username="octo")
			doc.save(ignore_permissions=True)
		if values:
			frappe.db.set_value("User", email, values)
		frappe.db.commit()
		frappe.set_user("Guest")
		return email

	def stored(self, email: str) -> tuple:
		"""What a sign-in must leave alone: the address, the username, and the GitHub ids it holds."""
		doc = frappe.get_doc("User", email)
		ids = [row.userid for row in doc.social_logins if row.provider == "github"]
		return doc.name, doc.email, doc.username, ids

	def test_a_changed_email_still_opens_the_same_account(self):
		email = self.account("old", self.github_id)
		new_email = self.new_address("moved")
		before = self.stored(email)

		for public in (False, True):
			with self.subTest(public_email=public):
				self.github_sign_in(new_email, public_email=public)
				self.assertEqual(self.signed_in(), email)
				self.assertFalse(frappe.db.exists("User", {"email": new_email}))
				self.assertEqual(self.stored(email), before)

	def test_the_old_address_still_gets_a_code_for_that_account(self):
		email = self.account("oldcode", self.github_id)
		self.github_sign_in(self.new_address("movedcode"))
		self.assertEqual(self.signed_in(), email)

		self.login_manager.reset_mock()
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		self.assertEqual(self.signed_in(), email)

	def test_an_unknown_id_matches_by_email_and_is_stored(self):
		email = self.account("byemail")
		username = frappe.db.get_value("User", email, "username")
		self.github_sign_in(email.upper())
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(self.stored(email), (email, email, username, [str(self.github_id)]))

	def test_the_id_wins_over_another_accounts_email(self):
		by_id = self.account("byid", self.github_id)
		by_email = self.account("theirs")
		before = self.stored(by_id), self.stored(by_email)

		self.github_sign_in(by_email)
		self.assertEqual(self.signed_in(), by_id)
		self.assertEqual((self.stored(by_id), self.stored(by_email)), before)

	def test_a_disabled_account_is_refused_whatever_the_email(self):
		email = self.account("off", self.github_id, enabled=0)
		new_email = self.new_address("offmoved")
		for address in (email, new_email, self.account("offother")):
			with self.subTest(address=address):
				self.github_sign_in(address)
				self.login_manager.login_as.assert_not_called()
				self.assertNotIn("location", self.response)
		self.assertFalse(frappe.db.exists("User", {"email": new_email}))

	def test_a_new_github_login_leaves_the_username(self):
		email = self.account("renamed", self.github_id)
		before = self.stored(email)
		self.github_sign_in(self.new_address("renamedmoved"), login="octo-renamed")
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(self.stored(email), before)

	def test_when_two_accounts_hold_one_id_the_verified_email_decides(self):
		"""Neither the age of an account nor the id says which of them is theirs."""
		newer = self.account("pairnew", self.github_id, creation="2026-02-01 00:00:00")
		older = self.account("pairold", self.github_id, creation="2026-01-01 00:00:00")
		for holder in (newer, older):
			with self.subTest(holder=holder):
				self.github_sign_in(holder)
				self.assertEqual(self.signed_in(), holder)

		moved = self.new_address("pairmoved")
		self.github_sign_in(moved)
		self.assertEqual(self.signed_in(), moved, "an account of their own, never one of the two")

	def test_two_accounts_with_one_id_do_not_get_round_a_disabled_one(self):
		one = self.account("pairone", self.github_id, enabled=0)
		other = self.account("pairother", self.github_id)
		self.github_sign_in(one)
		self.login_manager.login_as.assert_not_called()

		frappe.db.set_value("User", other, "enabled", 0)
		new_email = self.new_address("pairoff")
		self.github_sign_in(new_email)
		self.login_manager.login_as.assert_not_called()
		self.assertFalse(frappe.db.exists("User", {"email": new_email}))

	def test_the_same_number_at_another_provider_is_someone_else(self):
		email = self.existing_user("google")
		frappe.set_user("Administrator")
		doc = frappe.get_doc("User", email)
		doc.set_social_login_userid("google", userid=self.github_id)
		doc.save(ignore_permissions=True)
		frappe.set_user("Guest")

		new_email = self.new_address("notgoogle")
		self.github_sign_in(new_email)
		self.assertEqual(self.signed_in(), new_email)

	def test_an_id_on_administrator_does_not_open_it(self):
		frappe.set_user("Administrator")
		frappe.get_doc(
			doctype="User Social Login",
			parent="Administrator",
			parenttype="User",
			parentfield="social_logins",
			provider="github",
			userid=str(self.github_id),
		).db_insert()
		self.addCleanup(frappe.db.commit)
		self.addCleanup(frappe.db.delete, "User Social Login", {"userid": str(self.github_id)})
		email = self.account("notadmin")
		self.github_sign_in(email)
		self.assertEqual(self.signed_in(), email)

	def test_a_new_person_gets_an_account(self):
		email = self.new_address("hub")
		login = f"si-{frappe.generate_hash(length=8)}"
		self.github_sign_in(email, login=login)
		self.assertEqual(self.signed_in(), email)
		self.assertEqual(self.stored(email), (email, email, login, [str(self.github_id)]))

	def test_an_email_github_has_not_verified_opens_nothing(self):
		email = self.account("unverified")
		with self.assertRaisesRegex(frappe.ValidationError, "Email not verified"):
			self.github_sign_in(email, verified=False)
		self.login_manager.login_as.assert_not_called()
		self.assertEqual(self.stored(email)[3], [])

	def test_a_forged_state_is_refused_for_a_known_id(self):
		self.account("state", self.github_id)
		self.github_sign_in(self.new_address("statemoved"), state="forged")
		self.login_manager.login_as.assert_not_called()
		self.assertNotIn("location", self.response)

	def test_a_known_id_goes_back_to_the_page_it_came_from(self):
		self.account("next", self.github_id)
		self.github_sign_in(self.new_address("nextmoved"), next_page="/u/octo/deals")
		self.assertEqual(self.response.location, "/u/octo/deals")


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

	def test_finishing_without_a_photo_works(self):
		"""The page sends `user_image: null` for someone with no photo, which is every new email account."""
		picked = f"si-p-{frappe.generate_hash(length=6)}"
		with self.set_user(self.email):
			result = sign_in.finish_welcome(username=picked, full_name="Ada", user_image=None)
		self.assertEqual(result, {"redirect": "/"})
		self.assertFalse(welcome.pending(self.email))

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

	def test_the_username_cannot_change_once_a_prototype_names_it(self):
		"""Or their words are shown as the next person's who takes the name."""
		username = frappe.db.get_value("User", self.email, "username")
		owner = utils.make_user(
			f"si-t-{frappe.generate_hash(length=6)}", f"si-t-{frappe.generate_hash(length=6)}"
		)
		self.addCleanup(utils.drop_user, owner)
		doc = utils.make_prototype(owner, "si-named", is_public=True)
		self.addCleanup(utils.drop_prototype, doc.name)

		with self.set_user(self.email), self.assertRaises(frappe.PermissionError):
			viewer_api.comment_add(name=doc.name, text="hello", anchor=json.dumps(ANCHOR))
		self.assertFalse(frappe.db.exists("Sketch Comment", {"prototype": doc.name}))

		comments.add_thread(doc.name, comments.Actor(username, self.email, False), ANCHOR, "hello")
		with self.assertRaises(frappe.ValidationError):
			welcome.finish(self.email, f"si-p-{frappe.generate_hash(length=6)}", "Grace", "")
		self.assertEqual(welcome.finish(self.email, username, "Grace", ""), {"redirect": welcome.HOME})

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

		path = f"/u/{utils.username_of(self.email)}/si-view?commenting=1"
		response = self.get(path)
		self.assertEqual(response.status_code, 302)
		self.assertEqual(response.headers["Location"], welcome.PATH)
		self.assertEqual(unquote(response.cookies.get("sketch_after_login")).strip('"'), path)

	def test_anyone_else_is_sent_home_from_welcome(self):
		response = self.get(welcome.PATH)
		self.assertEqual(response.status_code, 302)
		self.assertTrue(response.headers["Location"].endswith(welcome.HOME))
		self.assertEqual(self.get("/").status_code, 200)


class TestInstall(IntegrationTestCase):
	def test_existing_accounts_never_see_the_step(self):
		self.assertTrue(frappe.db.has_column("User", welcome.FIELD))
		self.assertEqual(frappe.get_meta("User").get_field(welcome.FIELD).default, "0")
