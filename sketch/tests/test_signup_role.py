# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The role of a new account, on the Frappe that has Portal Settings and on the ones that don't.

This site runs one Frappe. The newer one is stood in for: its two functions, with the signatures they have there, and
how its `login_oauth_user` finds and makes a User.
"""

from contextlib import contextmanager
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import oauth
from frappe.website.doctype.website_settings import website_settings

from sketch import github_sign_in, install, organisation, sign_in, signup_role
from sketch.tests import utils
from sketch.user_hooks import SKETCH_ROLE

#: Any role that is there, and is not Sketch's.
OTHER = "Website Manager"


@contextmanager
def newer_frappe(*named: str):
	"""Website Settings names the roles, and nothing is left of Portal Settings."""
	found = list(named)

	def get_signup_roles() -> list[str]:
		return found

	def add_signup_role(role: str):
		if role not in found:
			found.append(role)

	with (
		mock.patch.object(website_settings, "get_signup_roles", get_signup_roles, create=True),
		mock.patch.object(website_settings, "add_signup_role", add_signup_role, create=True),
		no_portal(),
	):
		yield found


@contextmanager
def no_portal():
	"""Reading or writing Portal Settings fails, as it does where the DocType is gone."""
	single, value, exists = frappe.get_single, frappe.db.get_single_value, frappe.db.exists

	def refuse(call):
		def asked(doctype, *args, **kwargs):
			if doctype == signup_role.PORTAL:
				raise frappe.DoesNotExistError(doctype)
			return call(doctype, *args, **kwargs)

		return asked

	def there(*args, **kwargs):
		return None if args == ("DocType", signup_role.PORTAL) else exists(*args, **kwargs)

	with (
		mock.patch.object(frappe, "get_single", refuse(single)),
		mock.patch.object(frappe.db, "get_single_value", refuse(value)),
		mock.patch.object(frappe.db, "exists", there),
	):
		yield


class TestSignupRole(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.clear_document_cache, signup_role.PORTAL, signup_role.PORTAL)
		# Install commits. This test keeps everything in its transaction.
		commit = mock.patch.object(frappe.db, "commit")
		commit.start()
		self.addCleanup(commit.stop)

	def portal_names(self, role: str | None) -> None:
		if not frappe.db.exists("DocType", signup_role.PORTAL):
			self.skipTest("this Frappe has no Portal Settings")
		frappe.db.set_single_value(signup_role.PORTAL, "default_role", role)

	def by_code(self) -> list[str]:
		email = f"d2t-role-{frappe.generate_hash(length=8)}@example.com"
		return self.held(sign_in._make_user(email))

	def by_github(self) -> list[str]:
		"""Core's own code for a GitHub sign-in, up to the session."""
		github_id = frappe.generate_hash(length=10)
		email = f"d2t-role-{github_id}@example.com"
		info = {"id": github_id, "email": email, "name": "Rae", "login": f"d2t-{github_id}"}
		allowed = "frappe.integrations.doctype.social_login_key.social_login_key.provider_allows_signup"
		with mock.patch(allowed, return_value=True):
			oauth.update_oauth_user(email, info, "github")
		return self.held(organisation.account_with(email))

	def held(self, user: str) -> list[str]:
		return frappe.get_all("Has Role", filters={"parenttype": "User", "parent": user}, pluck="role")

	# ------------------------------------------------------------ Portal Settings

	def test_the_older_frappe_names_one_role(self):
		self.portal_names(SKETCH_ROLE)
		self.assertEqual(signup_role.roles(), [SKETCH_ROLE])
		self.assertEqual((self.by_code(), self.by_github()), ([SKETCH_ROLE], [SKETCH_ROLE]))

	def test_a_site_that_names_none_still_gives_sketchs(self):
		self.portal_names(None)
		self.assertEqual((self.by_code(), self.by_github()), ([SKETCH_ROLE], [SKETCH_ROLE]))

	def test_install_names_it_on_the_older_frappe(self):
		self.portal_names(None)
		install.setup_site_settings()
		self.assertEqual(frappe.db.get_single_value(signup_role.PORTAL, "default_role"), SKETCH_ROLE)

	# ------------------------------------------------------------ the newer ones

	def test_the_newer_frappe_names_several(self):
		with newer_frappe(SKETCH_ROLE, OTHER):
			self.assertEqual(signup_role.roles(), [SKETCH_ROLE, OTHER])
			self.assertEqual(sorted(self.by_code()), sorted([SKETCH_ROLE, OTHER]))

	def test_a_newer_site_that_names_none_still_gives_sketchs(self):
		with newer_frappe():
			self.assertEqual(self.by_code(), [SKETCH_ROLE])

	def test_install_names_it_on_the_newer_frappe_and_drops_no_other(self):
		with newer_frappe(OTHER) as found:
			install.setup_site_settings()
			install.setup_site_settings()
			self.assertEqual(found, [OTHER, SKETCH_ROLE])

	def test_a_frappe_with_neither_still_gives_sketchs(self):
		with no_portal():
			install.setup_site_settings()
			self.assertEqual(self.by_code(), [SKETCH_ROLE])

	# ------------------------------------------------------------ an id that is no email

	def github(self, info: dict, account: str | None = None) -> str:
		"""`github_sign_in.finish` with the newer core: it finds the User by email, and a new one's id is random."""

		def login_oauth_user(data: dict, *, provider: str, state: str) -> None:
			user = organisation.account_with(data["email"])
			if not user:
				user = utils.make_user(f"role-{frappe.generate_hash(length=8)}", f"d2t-{info['id']}")
				frappe.db.set_value("User", user, "email", data["email"])
			frappe.set_user(user)

		self.addCleanup(frappe.set_user, "Administrator")
		with mock.patch.object(oauth, "login_oauth_user", login_oauth_user):
			github_sign_in.finish(info, "", account=account, others=[f"rae@{self.work}"])
		return frappe.session.user

	def test_github_sign_in_where_an_accounts_id_is_no_email(self):
		token = frappe.generate_hash(length=8)
		self.work = f"d2t-{token}.example"
		info = {"id": token, "email": f"rae.{token}@gmail.com", "email_verified": True}

		user = self.github(info)
		self.assertNotEqual(user, info["email"])
		self.assertEqual(organisation.unproved(user), [f"rae@{self.work}"], "what GitHub names is kept")

		frappe.set_user("Guest")
		changed = {**info, "email": f"rae.new.{token}@gmail.com"}
		self.assertEqual(
			self.github(changed, account=user), user, "found by its GitHub id, and signed in again"
		)
