# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The whole GitHub callback, with core's own login. Only GitHub's answers are stood in for."""

from unittest.mock import MagicMock, patch

import frappe
from frappe.handler import execute_cmd
from frappe.tests import IntegrationTestCase
from frappe.utils.oauth import create_oauth_state

CALLBACK = "frappe.integrations.oauth2_logins.login_via_github"


class TestGithubSignIn(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.email = f"real-{frappe.generate_hash(length=8)}@example.com"
		self.user = self.make_user(self.email)
		self.login_manager = MagicMock()
		self.borrow("login_manager", self.login_manager)

	def make_user(self, email: str) -> str:
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Real", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		self.addCleanup(self.delete_user, user.name)
		return user.name

	def delete_user(self, name: str) -> None:
		frappe.set_user("Administrator")
		frappe.delete_doc("User", name, force=True, ignore_permissions=True)
		frappe.db.commit()

	def borrow(self, name: str, value) -> None:
		"""Lend `frappe.local` a value for this test, and put back what was there."""
		if hasattr(frappe.local, name):
			self.addCleanup(setattr, frappe.local, name, getattr(frappe.local, name))
		else:
			self.addCleanup(lambda: hasattr(frappe.local, name) and delattr(frappe.local, name))
		setattr(frappe.local, name, value)

	def sign_in(self, email: str) -> None:
		answers = {
			"user": {"id": 4321, "login": "octo", "name": "Octo Cat", "email": None},
			"/user/emails": [{"email": email, "primary": True, "verified": True}],
		}
		session = MagicMock()
		session.get.side_effect = lambda url, **kwargs: MagicMock(json=lambda: answers[url])
		flow = MagicMock()
		flow.get_auth_session.return_value = session

		frappe.set_user("Guest")  # clears the form, so it comes first
		self.login_manager.reset_mock()
		self.borrow("response", frappe._dict())
		self.borrow("request", MagicMock(method="GET"))
		self.borrow("form_dict", frappe._dict(code="code", state=create_oauth_state(None)))
		with patch("frappe.utils.oauth.get_oauth2_flow", return_value=flow):
			execute_cmd(CALLBACK)

	def test_an_address_that_is_only_spelled_alike_does_not_open_the_account(self):
		for address in (
			self.email.replace("example", "\u00e9xample"),
			self.email.replace("real", "re\u0301al"),
			f"{self.email} ",
		):
			with self.subTest(address=address):
				self.assertTrue(frappe.db.exists("User", address), "the database does match it")
				with self.assertRaises(frappe.PermissionError):
					self.sign_in(address)
				self.login_manager.login_as.assert_not_called()
		self.assertFalse(frappe.db.exists("User Social Login", {"parent": self.user, "provider": "github"}))

	def test_the_exact_address_opens_it_whatever_the_capitals(self):
		self.sign_in(self.email.replace("real", "Real"))
		self.login_manager.login_as.assert_called_once_with(self.user)
