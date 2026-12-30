# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The whole sign-in callback through Frappe's own web app. Only the provider's answers are stood in for.

A sign-in opens an account only by its exact address (`sketch.sign_in`), whichever of core's callback
URLs it comes back to.
"""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from sketch.tests import utils

#: Every URL that runs a provider's callback: each version of the API, core's old name for the
#: GitHub one (`override_whitelisted_methods` in `frappe/hooks.py`), the one form field that names a method, and
#: the callback for a provider the site added itself, which takes any.
GITHUB = (
	"/api/method/frappe.integrations.oauth2_logins.login_via_github?",
	"/api/v1/method/frappe.integrations.oauth2_logins.login_via_github?",
	"/api/v2/method/frappe.integrations.oauth2_logins.login_via_github?",
	"/api/method/frappe.www.login.login_via_github?",
	"/api/v2/method/frappe.www.login.login_via_github?",
	*(["/?cmd=frappe.www.login.login_via_github&"] if utils.RUNS_CMD else []),
	"/api/method/frappe.integrations.oauth2_logins.custom/github?",
	"/api/method/frappe.integrations.oauth2_logins.custom/GitHub?",
)
OTHERS = {
	"google": "/api/method/frappe.integrations.oauth2_logins.login_via_google?",
	"facebook": "/api/method/frappe.integrations.oauth2_logins.login_via_facebook?",
}


class TestGithubSignIn(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.email = f"real-{frappe.generate_hash(length=8)}@example.com"
		self.user = self.make_user(self.email)

	def make_user(self, email: str) -> str:
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Real", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		self.addCleanup(self.delete_user, user.name)
		frappe.db.commit()
		return user.name

	def delete_user(self, name: str) -> None:
		frappe.set_user("Administrator")
		frappe.delete_doc("User", name, force=True, ignore_permissions=True)
		frappe.db.commit()

	def sign_in(self, email: str, path: str = GITHUB[0], provider: str = "github"):
		person = {"id": 4321, "login": "octo", "name": "Octo Cat"}
		if provider != "github":
			person |= {"email": email, "verified_email": True}
		answers = {"/user/emails": [{"email": email, "primary": True, "verified": True}]}
		session = MagicMock()
		session.get.side_effect = lambda url, **kwargs: MagicMock(json=lambda: answers.get(url, person))
		flow = MagicMock()
		flow.get_auth_session.return_value = session
		endpoints = {provider: {"api_endpoint": "me", "redirect_uri": path}}
		with (
			patch("frappe.utils.oauth.get_oauth2_flow", return_value=flow),
			patch("frappe.utils.oauth.get_oauth2_providers", return_value=endpoints),
		):
			state, cookies = utils.left_for_github()
			cookie = "; ".join(f"{name}={value}" for name, value in cookies.items())
			return utils.app_get(f"{path}code=code&state={state}", {"Cookie": cookie})

	def left_behind(self) -> tuple:
		"""What a sign-in leaves on the account: its sessions and its social login rows."""
		frappe.db.commit()
		rows = frappe.get_all("User Social Login", {"parent": self.user, "provider": ["!=", "frappe"]})
		return frappe.db.count("Sessions", {"user": self.user}), len(rows)

	def assert_refused(self, response) -> None:
		self.assertEqual(response.status_code, 403, response.text[:400])
		cookies = "".join(response.headers.getlist("Set-Cookie"))
		self.assertNotIn(self.user, cookies)
		self.assertEqual(self.left_behind(), (0, 0))

	def test_an_address_that_is_only_spelled_alike_does_not_open_the_account(self):
		for address in (
			self.email.replace("example", "\u00e9xample"),
			self.email.replace("real", "re\u0301al"),
			f"{self.email} ",
		):
			with self.subTest(address=address):
				self.assertTrue(frappe.db.exists("User", address), "the database does match it")
				self.assert_refused(self.sign_in(address))

	def test_no_callback_url_opens_it(self):
		address = self.email.replace("example", "\u00e9xample")
		for path in GITHUB:
			with self.subTest(path=path):
				self.assert_refused(self.sign_in(address, path))
		for provider, path in OTHERS.items():
			with self.subTest(path=path):
				self.assert_refused(self.sign_in(address, path, provider))

	def test_an_emailed_link_for_a_look_alike_does_not_open_it(self):
		key = frappe.generate_hash()
		address = self.email.replace("example", "\u00e9xample")
		frappe.cache.set_value(f"one_time_login_key:{key}", address, expires_in_sec=60)
		self.assert_refused(utils.app_get(f"/api/method/frappe.www.login.login_via_key?key={key}"))

	def test_the_exact_address_opens_it_whatever_the_capitals(self):
		"""A personal one: a work address needs a code (`test_github_link.py`)."""
		self.email = self.email.replace("example.com", "gmail.com")
		self.user = self.make_user(self.email)
		for path in GITHUB:
			with self.subTest(path=path):
				response = self.sign_in(self.email.replace("real", "Real"), path)
				self.assertEqual(response.status_code, 302, response.text[:400])
		sessions, rows = self.left_behind()
		self.assertEqual((sessions > 0, rows), (True, 1))
