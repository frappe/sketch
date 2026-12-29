# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Settings → Organisation on the server: who may do what, and that a removed person stays out (`sketch.organisation_people`).

The rule under test is one line: from the request after a removal, nothing shared with the organisation opens for
that person, whichever way they come back, until an admin adds them back.
"""

import json
import threading
from unittest.mock import patch

import frappe
from frappe.model.rename_doc import rename_doc
from frappe.sessions import delete_session
from frappe.tests import set_user

from sketch import (
	access,
	account,
	api,
	comments,
	email_invites,
	github_sign_in,
	join,
	organisation,
	organisation_invites,
	organisation_people,
	sharing,
	sign_in,
	viewer_api,
	work_email,
)
from sketch.mcp import tools
from sketch.tests import utils
from sketch.tests.test_comments import ANCHOR
from sketch.tests.test_organisation import OrganisationCase
from sketch.tests.test_viewer_api import open_session

SLUG = "d2t-org-shared"
FILES = {"src/App.vue": "<template><p>for the organisation</p></template>\n"}
REMOVED_LINE = "Ask an admin to add you back."


class PeopleCase(OrganisationCase):
	def setUp(self):
		super().setUp()
		self.name = organisation.name_of(self.domain)
		self.addCleanup(self.drop_domain, self.domain)

	@staticmethod
	def drop_domain(domain: str) -> None:
		for doctype in (
			organisation.REMOVED,
			organisation.INVITE,
			organisation_people.LOG,
		):
			frappe.db.delete(doctype, {"domain": domain})
		frappe.db.delete(organisation_people.ADMIN, {"parent": domain})
		frappe.db.delete(organisation_people.ORGANISATION, {"name": domain})
		frappe.db.delete(organisation.CONFIRMED, {"email": ["like", f"%@{domain}"]})
		frappe.db.commit()

	def member(self, label: str, domain: str = "") -> str:
		"""An account whose login is a private address, with `label@domain` confirmed. The brief's normal person."""
		user = self.existing_user(label)
		self.assertTrue(organisation.confirm(user, f"{label}@{domain or self.domain}", organisation.CODE))
		return user

	def system_manager(self) -> str:
		user = self.existing_user("manager")
		with set_user("Administrator"):
			frappe.get_doc("User", user).add_roles("System Manager")
		return user

	def admin(self, label: str = "ana") -> str:
		user = self.member(label)
		self.call(user, organisation_people.become_admin)
		return user

	def call(self, user: str, method, *args, **kwargs):
		with set_user(user):
			return method(*args, **kwargs)

	def remove(self, admin: str, label: str, **kwargs) -> dict:
		return self.call(admin, organisation_people.remove_member, self.work_address(label), **kwargs)

	def overview(self, user: str) -> dict | None:
		return self.call(user, organisation_people.overview)

	def log(self) -> list[tuple]:
		return frappe.get_all(
			organisation_people.LOG,
			filters={"domain": self.domain},
			fields=["action", "person", "done_by"],
			order_by="creation asc, name asc",
			as_list=True,
		)

	def share(self, owner: str):
		doc = utils.make_prototype(owner, SLUG, files=FILES, access=access.DOMAIN)
		self.addCleanup(utils.drop_prototype, doc.name)
		return doc


class TestAdmins(PeopleCase):
	def test_an_organisation_starts_with_none_and_any_member_may_become_it(self):
		ana, bob = self.member("ana"), self.member("bob")
		self.assertEqual((self.overview(bob)["admins"], self.overview(bob)["is_admin"]), (0, False))

		self.assertEqual(self.call(ana, organisation_people.become_admin), {"is_admin": True})
		self.assertEqual(organisation_people.admins(self.domain), [ana])
		self.assertTrue(self.overview(ana)["is_admin"])
		self.assertEqual(self.log(), (("Became admin", "ana@" + self.domain, "ana@" + self.domain),))

		full_name = sharing.person(ana)["full_name"]
		self.assert_refused(
			f"{full_name} already manages {self.name}",
			call=lambda: self.call(bob, organisation_people.become_admin),
		)
		self.call(ana, organisation_people.become_admin)
		self.assertEqual(organisation_people.admins(self.domain), [ana])
		self.assertEqual(len(self.log()), 1, "asking twice changes nothing")

	def test_an_admin_shares_the_role_and_takes_it_back(self):
		ana, bob = self.admin(), self.member("bob")
		self.assertEqual(
			self.call(ana, organisation_people.make_admin, self.work_address("bob")), {"admins": 2}
		)
		self.assertEqual(organisation_people.admins(self.domain), [ana, bob])

		self.call(bob, organisation_people.remove_admin, self.work_address("ana"))
		self.assertEqual(organisation_people.admins(self.domain), [bob])
		self.assertTrue(organisation.includes(self.domain, ana), "still a member")
		self.assertEqual(
			[(action, by.split("@")[0]) for action, _who, by in self.log()],
			[("Became admin", "ana"), ("Made admin", "ana"), ("No longer admin", "bob")],
		)

	def test_the_last_admin_can_neither_step_down_nor_be_removed(self):
		ana, bob = self.admin(), self.member("bob")
		mine = self.work_address("ana")
		for call in (
			lambda: self.call(ana, organisation_people.remove_admin, mine),
			lambda: self.call(ana, organisation_people.remove_member, mine),
			lambda: self.call(ana, organisation_people.removal_preview, mine),
		):
			self.assert_refused("You're the only admin.", call=call)
		self.assertEqual(organisation_people.admins(self.domain), [ana])
		self.assertTrue(organisation.includes(self.domain, ana))

		self.call(ana, organisation_people.make_admin, self.work_address("bob"))
		self.call(ana, organisation_people.remove_member, mine)
		self.assertEqual(organisation_people.admins(self.domain), [bob])
		self.assertFalse(organisation.includes(self.domain, ana))

	def test_the_only_admins_account_goes_and_there_is_none_again(self):
		ana, bob = self.admin(), self.member("bob")
		self.call(ana, account.delete, ana, sharing.username_of(ana))

		self.assertFalse(frappe.db.exists("User", ana), "the role never blocks the delete")
		self.assertEqual(organisation_people.admins(self.domain), [])
		self.assertEqual(self.log()[-1][0], "No longer admin")
		self.call(bob, organisation_people.become_admin)
		self.assertEqual(organisation_people.admins(self.domain), [bob])

	def test_a_disabled_admin_counts_for_nothing(self):
		ana, bob, cal = self.admin(), self.member("bob"), self.member("cal")
		self.call(ana, organisation_people.make_admin, self.work_address("bob"))
		frappe.db.set_value("User", bob, "enabled", 0)
		self.assert_refused(
			"You're the only admin.",
			call=lambda: self.call(ana, organisation_people.remove_admin, self.work_address("ana")),
		)

		frappe.db.set_value("User", ana, "enabled", 0)
		self.call(cal, organisation_people.become_admin)
		frappe.db.set_value("User", ana, "enabled", 1)
		self.assertEqual(organisation_people.admins(self.domain), [cal], "the role does not come back")

	def test_only_a_member_here_is_made_admin(self):
		ana, other = self.admin(), f"other-{self.domain}"
		self.addCleanup(self.drop_domain, other)
		self.member("eve", other)
		stranger = self.existing_user("stranger")
		frappe.db.set_value("User", stranger, "email", self.work_address("unproved"))
		off = self.member("off")
		frappe.db.set_value("User", off, "enabled", 0)
		self.member("gone")
		self.remove(ana, "gone")
		for email in (
			f"eve@{other}",
			self.work_address("unproved"),
			self.work_address("off"),
			self.work_address("gone"),
			self.work_address("nobody"),
			"",
			ana,
		):
			for method in (
				organisation_people.make_admin,
				organisation_people.remove_admin,
				organisation_people.remove_member,
				organisation_people.removal_preview,
			):
				with self.subTest(email=email, method=method.__name__):
					self.assert_refused(
						f"That person is not in {self.name} any more.",
						frappe.DoesNotExistError,
						lambda method=method, email=email: self.call(ana, method, email),
					)
		self.assertEqual(organisation_people.admins(self.domain), [ana])


#: Every call that is an admin's alone, with arguments that would work for one.
def admin_calls(case: PeopleCase) -> dict:
	bob, new = case.work_address("bob"), case.work_address("new")
	return {
		"make_admin": lambda: organisation_people.make_admin(bob),
		"remove_admin": lambda: organisation_people.remove_admin(bob),
		"removal_preview": lambda: organisation_people.removal_preview(bob),
		"remove_member": lambda: organisation_people.remove_member(bob, True),
		"add_back": lambda: organisation_people.add_back("x"),
		"invited": organisation_people.invited,
		"removed": organisation_people.removed,
		"send": lambda: organisation_invites.send([new]),
		"resend": lambda: organisation_invites.resend(new),
		"cancel": lambda: organisation_invites.cancel(new),
	}


class TestWhoMay(PeopleCase):
	def setUp(self):
		super().setUp()
		self.ana, self.bob, self.cal = self.admin(), self.member("bob"), self.member("cal")

	def assert_all_refused(self, user: str) -> None:
		before = self.log()
		for name, call in admin_calls(self).items():
			with self.subTest(call=name, user=user):
				self.assertRaises(frappe.PermissionError, self.call, user, call)
		self.assertEqual(self.log(), before)
		self.assertEqual(organisation_people.admins(self.domain), [self.ana])
		self.assertTrue(organisation.includes(self.domain, self.bob))
		self.assertFalse(frappe.db.count(organisation.INVITE, {"domain": self.domain}))

	def test_a_member_may_use_none_of_an_admins_calls(self):
		self.assert_all_refused(self.cal)
		seen = self.overview(self.cal)
		self.assertEqual((seen["invited"], seen["removed"], seen["is_admin"]), (None, None, False))

	def test_a_guest_may_use_nothing(self):
		self.assert_all_refused("Guest")
		for call in (
			organisation_people.overview,
			organisation_people.members,
			organisation_people.become_admin,
			lambda: join.status(self.domain),
		):
			self.assertRaises(frappe.PermissionError, self.call, "Guest", call)

	def test_an_admin_of_another_organisation_may_do_nothing_here(self):
		other = f"other-{self.domain}"
		self.addCleanup(self.drop_domain, other)
		eve = self.member("eve", other)
		self.call(eve, organisation_people.become_admin)
		for name in ("make_admin", "remove_admin", "removal_preview", "remove_member", "add_back"):
			with self.subTest(call=name):
				self.assertRaises(frappe.DoesNotExistError, self.call, eve, admin_calls(self)[name])
		for name in ("send", "resend", "cancel"):
			with self.subTest(call=name):
				self.assert_refused(
					f"Only @{other} emails can join.",
					call=lambda name=name: self.call(eve, admin_calls(self)[name]),
				)
		rows = self.call(eve, organisation_people.members)["rows"]
		self.assertEqual([row["email"] for row in rows], [f"eve@{other}"])

	def test_somebody_with_no_organisation_sees_nothing(self):
		nobody = self.existing_user("nobody")
		self.assertIsNone(self.overview(nobody))
		self.assert_all_refused(nobody)
		self.assertRaises(frappe.PermissionError, self.call, nobody, organisation_people.members)
		self.assertRaises(frappe.PermissionError, self.call, nobody, organisation_people.become_admin)

	def test_a_system_manager_has_no_power_here_outside_desk(self):
		manager = self.system_manager()
		self.assert_all_refused(manager)

	def test_an_admin_who_is_removed_or_steps_down_loses_every_call(self):
		self.call(self.ana, organisation_people.make_admin, self.work_address("cal"))
		self.call(self.ana, organisation_people.remove_admin, self.work_address("cal"))
		self.assert_all_refused(self.cal)
		self.call(self.ana, organisation_people.make_admin, self.work_address("cal"))
		self.remove(self.ana, "cal")
		self.assert_all_refused(self.cal)

	def test_the_calls_that_change_something_are_post_only(self):
		for module, names in {
			organisation_people: ("become_admin", "make_admin", "remove_admin", "remove_member", "add_back"),
			organisation_invites: ("send", "resend", "cancel"),
		}.items():
			for name in names:
				method = getattr(module, name)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[method], ("POST",), name)
				self.assertNotIn(method, frappe.guest_methods)


class TestRemoval(PeopleCase):
	def setUp(self):
		super().setUp()
		utils.require_runtime()
		self.ana, self.bob = self.admin(), self.member("bob")
		self.doc = self.share(self.ana)

	def ways_in(self, user: str) -> dict[str, bool]:
		owner = sharing.username_of(self.ana)
		ref = f"{owner}/{SLUG}"
		with set_user(user):
			listed = tools.call_tool("list_prototypes", {})["structuredContent"]["prototypes"]
			return {
				"member": organisation.includes(self.domain, user),
				"of": (organisation.of(user) or {}).get("domain") == self.domain,
				"view": sharing.can_view(self.doc.name, user),
				"take": sharing.can_take(self.doc.name, user),
				"organisation screen": bool(api.organisation_prototypes()["items"]),
				"session": bool(api.get_session()["organisation"]),
				"files": self._allowed(lambda: api.list_prototype_files(SLUG, owner)),
				"read comments": self._allowed(lambda: viewer_api.comments_list(self.doc.name)),
				"comment": self._allowed(
					lambda: viewer_api.comment_add(self.doc.name, frappe.as_json(ANCHOR), "hello")
				),
				"agent": not tools.call_tool("list_files", {"prototype": ref})["isError"],
				"listed for the agent": ref in [row["slug"] for row in listed],
				"people": self._allowed(organisation_people.members),
			}

	def _allowed(self, call) -> bool:
		try:
			call()
		except (frappe.DoesNotExistError, frappe.PermissionError):
			return False
		return True

	def assert_out(self, user: str) -> None:
		found = self.ways_in(user)
		self.assertEqual(found, dict.fromkeys(found, False))
		self.assertTrue(organisation.removed_from(self.domain, user))

	def assert_in(self, user: str) -> None:
		found = self.ways_in(user)
		# An agent works on its person's own prototypes and the ones they are invited to, never on the organisation's.
		self.assertEqual((found.pop("agent"), found.pop("listed for the agent")), (False, False))
		self.assertEqual(found, dict.fromkeys(found, True))

	def test_it_closes_every_way_in_and_keeps_the_account(self):
		mine = utils.make_prototype(self.bob, "d2t-org-bobs", files=FILES)
		self.addCleanup(utils.drop_prototype, mine.name)
		open_to_all = utils.make_prototype(self.ana, "d2t-org-public", files=FILES, access=access.PUBLIC)
		self.addCleanup(utils.drop_prototype, open_to_all.name)
		self.assert_in(self.bob)

		self.remove(self.ana, "bob")

		self.assert_out(self.bob)
		self.assertTrue(sharing.can_view(mine.name, self.bob))
		self.assertTrue(sharing.can_view(open_to_all.name, self.bob))
		self.assertEqual(frappe.db.get_value("User", self.bob, "enabled"), 1)
		self.assertEqual(self.log()[-1], ("Removed", "bob@" + self.domain, "ana@" + self.domain))

	def test_signing_in_again_with_a_code_changes_nothing(self):
		self.remove(self.ana, "bob")
		email = self.work_address("bob")
		frappe.set_user("Guest")
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		self.assertEqual(self.signed_in(), self.bob, "the address still opens their own account")
		self.assert_out(self.bob)

	def test_signing_in_with_github_changes_nothing(self):
		self.remove(self.ana, "bob")
		for address in (self.work_address("bob"), self.work_address("bobby")):
			organisation.confirm(self.bob, address, organisation.GITHUB)
			self.assert_out(self.bob)

	def test_confirming_the_address_again_says_so_only_after_the_code(self):
		self.remove(self.ana, "bob")
		email = self.work_address("bob")
		with set_user(self.bob):
			self.assertEqual(work_email.send_code(email)["email"], email, "asking for a code says nothing")
			self.assert_refused("That code didn't work", call=lambda: work_email.confirm(email, "000000x"))
			self.assert_refused(
				f"You were removed from {self.name}. {REMOVED_LINE}",
				work_email.RemovedFromOrganisationError,
				lambda: work_email.confirm(email, self.sent[email]),
			)
		self.assert_out(self.bob)

	def test_another_address_at_the_domain_is_out_too_even_after_the_account_is_deleted(self):
		self.remove(self.ana, "bob")
		second = self.work_address("bob.b")
		self.assert_refused(REMOVED_LINE, call=lambda: self.confirm_as(self.bob, second))
		frappe.db.rollback()  # as the refused request ends
		self.assert_out(self.bob)

		frappe.set_user("Administrator")
		utils.drop_user(self.bob)
		again = self.existing_user("again")
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(second)))
		self.assert_refused(REMOVED_LINE, call=lambda: self.confirm_as(again, second))
		frappe.db.rollback()
		self.assert_out(again)

	def test_a_new_account_with_the_address_is_out_with_every_address_after_it(self):
		self.remove(self.ana, "bob")
		self.call(self.bob, account.delete, self.bob, sharing.username_of(self.bob))
		self.assertFalse(frappe.db.exists("User", self.bob))

		email = self.work_address("bob")
		frappe.set_user("Guest")
		self.addCleanup(self.drop_account_at, email)
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		again = self.signed_in()
		self.assertEqual(again, email, "a new account")
		self.assert_out(again)
		organisation.confirm(again, self.work_address("bob.new"), organisation.CODE)
		self.assert_out(again)

	def drop_account_at(self, email: str) -> None:
		frappe.set_user("Administrator")
		frappe.delete_doc("User", email, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.commit()

	def test_a_new_account_with_the_same_login_is_out(self):
		"""They deleted their account and signed up again with the private address, then confirm an address nobody knew."""
		self.remove(self.ana, "bob")
		username = sharing.username_of(self.bob)
		self.call(self.bob, account.delete, self.bob, username)
		label = self.bob.removeprefix(f"{utils.PREFIX}-").removesuffix("@example.com")
		self.assertEqual(utils.make_user(label, username), self.bob)
		organisation.confirm(self.bob, self.work_address("never-seen"), organisation.CODE)
		self.assert_out(self.bob)

	def test_the_login_address_at_the_domain_is_out_though_it_was_never_confirmed(self):
		login = self.work_address("bob.login")
		frappe.db.set_value("User", self.bob, "email", login)
		self.remove(self.ana, "bob")
		frappe.db.set_value("User", self.bob, "email", self.bob)
		other = self.existing_user("other")
		organisation.confirm(other, login, organisation.CODE)
		self.assert_out(other)

	def test_a_renamed_account_stays_out(self):
		self.remove(self.ana, "bob")
		new = f"{utils.PREFIX}-renamed-{frappe.generate_hash(length=6)}@example.com"
		self.addCleanup(self._drop, new)
		frappe.set_user("Administrator")
		# Core sweeps owner fields in a background job. Not this test's, and a full queue refuses it.
		with patch.dict(frappe.flags, {"in_personal_data_deletion": True}):
			rename_doc("User", self.bob, new, force=True, show_alert=False)
		self.assert_out(new)
		organisation.confirm(new, self.work_address("after-rename"), organisation.CODE)
		self.assert_out(new)

	def test_a_removed_address_does_not_take_a_member_out(self):
		"""Somebody else at work proves a leaver's old address. It gives them nothing and costs them nothing."""
		cal = self.member("cal")
		self.remove(self.ana, "bob")
		frappe.set_user("Administrator")
		utils.drop_user(self.bob)
		organisation.confirm(cal, self.work_address("bob"), organisation.CODE)
		self.assertTrue(organisation.includes(self.domain, cal))
		self.assertEqual(organisation.of(cal)["email"], self.work_address("cal"))
		self.assertFalse(organisation.removed_from(self.domain, cal))
		self.assertEqual(self.overview(self.ana)["removed"]["total"], 1)

	def test_removed_from_one_domain_keeps_the_other(self):
		other = f"other-{self.domain}"
		self.addCleanup(self.drop_domain, other)
		organisation.confirm(self.bob, f"bob@{other}", organisation.GITHUB)
		self.remove(self.ana, "bob")
		self.assertEqual(organisation.of(self.bob), {"email": f"bob@{other}", "domain": other})
		self.assertFalse(sharing.can_view(self.doc.name, self.bob))
		self.assertFalse(organisation.removed_from(other, self.bob))

	def test_a_subdomain_is_another_organisation(self):
		sub = f"sub.{self.domain}"
		self.addCleanup(self.drop_domain, sub)
		sam = self.member("bob", sub)
		self.assertEqual(self.overview(sam)["members"]["everyone"], 1)
		self.remove(self.ana, "bob")
		self.assertTrue(organisation.includes(sub, sam))
		self.assertEqual(self.overview(sam)["admins"], 0)

	def test_look_alike_addresses_are_not_the_person(self):
		self.remove(self.ana, "bob")
		for spelling in ("b\u00f6b", "bob\u200b", "bob ", "\u0432ob"):
			email = f"{spelling}@{self.domain}"
			with self.subTest(email=email):
				self.assertRaises(
					(frappe.DoesNotExistError, frappe.ValidationError),
					self.call,
					self.ana,
					organisation_people.make_admin,
					email,
				)
				self.assertFalse(organisation.confirm(self.bob, email, organisation.CODE))
		self.assert_out(self.bob)
		self.assertEqual(
			frappe.get_all(organisation.REMOVED, filters={"domain": self.domain}, pluck="email"),
			[self.work_address("bob")],
		)

	def test_an_owner_who_was_removed(self):
		"""What they shared stays shared, and they can share nothing new with the organisation."""
		theirs = utils.make_prototype(self.bob, "d2t-org-theirs", files=FILES, access=access.DOMAIN)
		self.addCleanup(utils.drop_prototype, theirs.name)
		self.remove(self.ana, "bob")
		self.assertTrue(sharing.can_view(theirs.name, self.ana))
		with set_user(self.bob):
			self.assertTrue(sharing.can_view(theirs.name, self.bob))
			doc = frappe.get_doc(sharing.PROTOTYPE, theirs.name)
			doc.title = "Still theirs"
			doc.save()
			api.set_access("d2t-org-theirs", access.INVITED)
			self.assert_refused(
				"Add your work email first.", call=lambda: api.set_access("d2t-org-theirs", access.DOMAIN)
			)
		self.assertFalse(sharing.can_view(theirs.name, self.ana))

	def test_a_removed_person_is_suggested_to_nobody_and_sees_nobody(self):
		cal = self.member("cal")
		doc = utils.make_prototype(cal, "d2t-org-cals", files=FILES)
		self.addCleanup(utils.drop_prototype, doc.name)
		username = sharing.username_of(self.bob)
		self.assertEqual([one["username"] for one in sharing.search(doc, username)], [username])
		self.remove(self.ana, "bob")
		self.assertEqual(sharing.search(doc, username), [])

		mine = utils.make_prototype(self.bob, "d2t-org-bobs", files=FILES)
		self.addCleanup(utils.drop_prototype, mine.name)
		self.assertEqual(sharing.search(mine, sharing.username_of(cal)), [])

	def test_their_comments_stay_and_are_marked_as_without_access(self):
		with set_user(self.bob):
			viewer_api.comment_add(self.doc.name, frappe.as_json(ANCHOR), "from bob")
		self.remove(self.ana, "bob")
		username = sharing.username_of(self.bob)
		self.assertEqual(sharing.without_access(self.doc.name, [username]), {username})
		self.assertTrue(frappe.db.exists(comments.COMMENT, {"prototype": self.doc.name, "author": username}))

	def test_the_prototypes_they_were_invited_to(self):
		cal, eve = self.member("cal"), self.existing_user("eve")
		by_name = utils.make_prototype(cal, "d2t-org-cals", files=FILES)
		by_work = utils.make_prototype(self.ana, "d2t-org-by-work", files=FILES)
		by_private = utils.make_prototype(self.ana, "d2t-org-by-private", files=FILES)
		outside = utils.make_prototype(eve, "d2t-org-outside", files=FILES)
		for doc in (by_name, by_work, by_private, outside):
			self.addCleanup(utils.drop_prototype, doc.name)
		private = f"bob.{frappe.generate_hash(length=8)}@gmail.com"
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"name": private})
		organisation.confirm(self.bob, private, organisation.CODE)
		username = sharing.username_of(self.bob)
		sharing.invite(by_name, username)
		sharing.invite(outside, username)
		sharing.invite(by_work, self.work_address("bob"))
		sharing.invite(by_private, private)

		preview = self.call(self.ana, organisation_people.removal_preview, self.work_address("bob"))
		self.assertEqual(
			preview, {"prototypes": 2}, "a count with the private one in it would name whose it is"
		)

		self.assertEqual(self.remove(self.ana, "bob", from_prototypes=True), {"prototypes": 2})
		self.assertFalse(sharing.can_view(by_name.name, self.bob))
		self.assertFalse(sharing.can_view(by_work.name, self.bob))
		self.assertTrue(sharing.can_view(outside.name, self.bob), "nobody here owns it")
		self.assertTrue(email_invites.waiting(by_private.name), "its owner still sees the invite")

	def test_unticked_they_keep_their_invitations(self):
		doc = utils.make_prototype(self.ana, "d2t-org-named", files=FILES)
		self.addCleanup(utils.drop_prototype, doc.name)
		sharing.invite(doc, sharing.username_of(self.bob))
		self.assertEqual(self.remove(self.ana, "bob"), {"prototypes": 0})
		self.assertTrue(sharing.can_view(doc.name, self.bob))

	def test_adding_back_makes_a_member_and_never_an_admin(self):
		self.call(self.ana, organisation_people.make_admin, self.work_address("bob"))
		self.remove(self.ana, "bob")
		organisation.confirm(self.bob, self.work_address("bobby"), organisation.CODE)
		removed = self.overview(self.ana)["removed"]
		self.assertEqual((removed["total"], removed["rows"][0]["email"]), (1, self.work_address("bob")))

		self.call(self.ana, organisation_people.add_back, removed["rows"][0]["key"])
		self.assert_in(self.bob)
		self.assertEqual(organisation_people.admins(self.domain), [self.ana])
		self.assertEqual(self.overview(self.ana)["removed"], {"rows": [], "total": 0})
		self.assertEqual(self.log()[-1][:2], ("Added back", self.work_address("bob")))
		self.assert_refused(
			"already added back",
			frappe.DoesNotExistError,
			lambda: self.call(self.ana, organisation_people.add_back, removed["rows"][0]["key"]),
		)

	def test_a_person_who_came_back_under_a_new_account_is_one_row(self):
		self.remove(self.ana, "bob")
		frappe.set_user("Administrator")
		utils.drop_user(self.bob)
		again = self.existing_user("again")
		organisation.confirm(again, self.work_address("bob"), organisation.CODE)
		removed = self.overview(self.ana)["removed"]
		self.assertEqual((removed["total"], removed["rows"][0]["username"]), (1, sharing.username_of(again)))
		self.call(self.ana, organisation_people.add_back, removed["rows"][0]["key"])
		self.assertTrue(organisation.includes(self.domain, again))
		self.assertFalse(frappe.db.exists(organisation.REMOVED, {"domain": self.domain}))

	def test_a_list_never_shows_the_login_address(self):
		self.remove(self.ana, "bob")
		self.member("cal")
		seen = json.dumps(self.overview(self.ana))
		self.assertNotIn(self.bob, seen)
		self.assertNotIn(self.ana, seen)


class TestOpenSession(PeopleCase):
	"""Over HTTP: the tab that was open and the token that was working when they were removed."""

	def test_the_next_request_is_refused(self):
		utils.require_webserver()
		ana, bob = self.admin(), self.member("bob")
		doc = self.share(ana)
		invited = utils.make_prototype(ana, "d2t-org-invited", files=FILES)
		self.addCleanup(utils.drop_prototype, invited.name)
		sharing.invite(invited, sharing.username_of(bob))
		path = f"/u/{sharing.username_of(ana)}/{SLUG}"
		frappe.db.commit()
		sid, csrf = open_session(bob)
		self.addCleanup(delete_session, sid)
		cookie = {"Cookie": f"sid={sid}", "X-Frappe-CSRF-Token": csrf}
		rest = utils.api_auth_header(bob)
		from sketch.sketch.doctype.sketch_token import sketch_token

		agent = {"Authorization": f"Bearer {sketch_token.get_or_create(bob)}"}
		frappe.db.commit()

		def asks() -> list:
			call = {
				"name": "list_files",
				"arguments": {"prototype": f"{sharing.username_of(ana)}/{invited.slug}"},
			}
			rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call}
			tool = utils.request("POST", "/mcp", json=rpc, headers=agent)
			self.assertEqual(tool.status_code, 200, tool.text[:300])
			comment = {"name": doc.name, "anchor": json.dumps(ANCHOR), "text": "hello"}
			return [
				utils.request("GET", path, headers=cookie).status_code == 200,
				utils.request(
					"POST",
					"/api/method/sketch.viewer_api.comments_list",
					json={"name": doc.name},
					headers=cookie,
				).ok,
				utils.request(
					"POST", "/api/method/sketch.viewer_api.comment_add", json=comment, headers=cookie
				).ok,
				utils.request("GET", "/api/method/sketch.organisation_people.members", headers=rest).ok,
				not tool.json()["result"].get("isError"),
			]

		self.assertEqual(asks(), [True] * 5)
		self.remove(ana, "bob", from_prototypes=True)
		frappe.db.commit()
		self.assertEqual(asks(), [False] * 5)


class TestLists(PeopleCase):
	def test_who_is_listed_and_in_which_order(self):
		zed = self.admin("zed")
		bob, off = self.member("bob"), self.member("off")
		frappe.db.set_value("User", bob, "full_name", "Bob Baker")
		frappe.db.set_value("User", off, "enabled", 0)
		found = self.overview(bob)["members"]
		self.assertEqual((found["total"], found["everyone"]), (2, 2), "a disabled account is not listed")
		self.assertEqual(
			[(row["email"], row["is_admin"], row["is_you"]) for row in found["rows"]],
			[(self.work_address("zed"), True, False), (self.work_address("bob"), False, True)],
		)
		self.assertEqual(self.call(zed, api.get_session)["organisation_members"], 2)

	def test_two_addresses_are_one_person(self):
		ana = self.member("ana")
		organisation.confirm(ana, self.work_address("a.rao"), organisation.CODE)
		found = self.overview(ana)["members"]
		self.assertEqual([row["email"] for row in found["rows"]], [self.work_address("a.rao")])
		self.assertEqual(found["everyone"], 1)

	def test_search_and_batches_come_from_the_server(self):
		ana = self.admin()
		for number in range(3):
			user = self.member(f"p{number}")
			frappe.db.set_value("User", user, "full_name", f"Person 10{number}%")
		batch = organisation_people.BATCH
		self.addCleanup(setattr, organisation_people, "BATCH", batch)
		organisation_people.BATCH = 2

		def seen(**kwargs):
			found = self.call(ana, organisation_people.members, **kwargs)
			return [row["email"].split("@")[0] for row in found["rows"]], found["total"], found["everyone"]

		self.assertEqual(seen(), (["ana", "p0"], 4, 4))
		self.assertEqual(seen(start=2), (["p1", "p2"], 4, 4))
		self.assertEqual(seen(start=4), ([], 4, 4))
		self.assertEqual(seen(start=-5), (["ana", "p0"], 4, 4))
		self.assertEqual(seen(search="PERSON 101"), (["p1"], 1, 4))
		self.assertEqual(seen(search="p2@"), (["p2"], 1, 4))
		self.assertEqual(seen(search="100%"), (["p0"], 1, 4), "a typed % is a character")
		self.assertEqual(seen(search="_"), ([], 0, 4))
		self.assertEqual(seen(search=self.domain.split(".")[0]), ([], 0, 4), "the domain is everybody's")
		self.assertEqual(seen(search="' or 1=1 -- "), ([], 0, 4))


class TestAtOnce(PeopleCase):
	"""Each call on its own connection, as two requests are."""

	def together(self, *calls) -> list:
		site, sites_path = frappe.local.site, frappe.local.sites_path
		frappe.db.commit()
		results, gate = [None] * len(calls), threading.Barrier(len(calls), timeout=20)

		def work(index, user, method, args):
			frappe.init(site, sites_path=sites_path)
			frappe.connect()
			try:
				frappe.set_user(user)
				# A read before the lock, as a request makes: its snapshot is older than the other's commit.
				organisation.of(user)
				gate.wait()
				results[index] = method(*args)
				frappe.db.commit()
			except Exception as error:
				frappe.db.rollback()
				results[index] = error
			finally:
				frappe.destroy()

		threads = [
			threading.Thread(target=work, args=(index, user, method, args))
			for index, (user, method, *args) in enumerate(calls)
		]
		for thread in threads:
			thread.start()
		for thread in threads:
			thread.join(timeout=60)
		frappe.db.rollback()
		return results

	def refusals(self, results: list) -> list[str]:
		for result in results:
			if isinstance(result, Exception):
				self.assertIsInstance(result, frappe.ValidationError | frappe.PermissionError, repr(result))
		return [str(result) for result in results if isinstance(result, Exception)]

	def test_two_become_admin_and_one_wins(self):
		for attempt in range(5):
			with self.subTest(attempt=attempt):
				self.drop_domain(self.domain)
				people = {label: self.member(f"{label}{attempt}") for label in ("ana", "bob")}
				results = self.together(
					*[(user, organisation_people.become_admin) for user in people.values()]
				)
				managing = organisation_people.admins(self.domain)
				self.assertEqual(len(managing), 1, results)
				refused = self.refusals(results)
				self.assertEqual(len(refused), 1, results)
				self.assertIn(f"{sharing.person(managing[0])['full_name']} already manages", refused[0])

	def test_two_admins_remove_each_other_and_one_stays(self):
		self.each_against_the_other(organisation_people.remove_member)

	def test_two_admins_take_the_role_from_each_other_and_one_stays(self):
		self.each_against_the_other(organisation_people.remove_admin)

	def test_two_admins_step_down_and_one_stays(self):
		self.each_against_the_other(organisation_people.remove_admin, itself=True)

	def each_against_the_other(self, method, itself: bool = False) -> None:
		for attempt in range(5):
			with self.subTest(attempt=attempt):
				self.drop_domain(self.domain)
				ana, bob = self.admin(f"ana{attempt}"), self.member(f"bob{attempt}")
				anas, bobs = self.work_address(f"ana{attempt}"), self.work_address(f"bob{attempt}")
				self.call(ana, organisation_people.make_admin, bobs)
				results = self.together(
					(ana, method, anas if itself else bobs), (bob, method, bobs if itself else anas)
				)
				self.assertEqual(len(organisation_people.admins(self.domain)), 1, results)
				self.assertEqual(len(self.refusals(results)), 1, results)


class TestDeskAndRest(PeopleCase):
	"""The tables themselves: closed to an ordinary user by every door, and open to a System Manager to put right."""

	DOCTYPES = (
		organisation_people.ORGANISATION,
		organisation_people.ADMIN,
		organisation_people.LOG,
		organisation.REMOVED,
		organisation.INVITE,
		organisation.CONFIRMED,
	)

	def test_an_ordinary_user_reaches_none_of_them_over_rest(self):
		utils.require_webserver()
		ana, bob = self.admin(), self.member("bob")
		self.member("cal")
		self.remove(ana, "cal")
		frappe.db.commit()
		rows = {
			organisation_people.ORGANISATION: {"domain": self.domain, "admins": [{"user": bob}]},
			organisation_people.ADMIN: {
				"parent": self.domain,
				"parenttype": organisation_people.ORGANISATION,
				"parentfield": "admins",
				"user": bob,
			},
			organisation_people.LOG: {
				"domain": self.domain,
				"action": "Removed",
				"person": "x",
				"done_by": "x",
			},
			organisation.REMOVED: {"domain": self.domain, "email": self.work_address("ana"), "user": ana},
			organisation.INVITE: {
				"domain": self.domain,
				"email": self.work_address("x"),
				"sent_on": "2026-01-01",
			},
			organisation.CONFIRMED: {"email": self.work_address("ceo"), "user": bob, "source": "Code"},
		}

		def everything() -> dict:
			return {
				doctype: frappe.get_all(doctype, fields=["*"], order_by="name") for doctype in self.DOCTYPES
			}

		before = everything()
		for user in (bob, ana):
			headers = utils.api_auth_header(user)
			for doctype, values in rows.items():
				name = next((row.name for row in before[doctype]), "x")
				doc = {"doctype": doctype, **values}
				for verb, path, body in (
					("GET", f"/api/resource/{doctype}", None),
					("GET", f"/api/resource/{doctype}/{name}", None),
					("GET", f"/api/v2/document/{doctype}/{name}", None),
					("POST", f"/api/resource/{doctype}", values),
					("PUT", f"/api/resource/{doctype}/{name}", values),
					("DELETE", f"/api/resource/{doctype}/{name}", None),
					("POST", "/api/method/frappe.client.insert", {"doc": doc}),
					("POST", "/api/method/frappe.client.save", {"doc": {**doc, "name": name}}),
					("POST", "/api/method/frappe.client.delete", {"doctype": doctype, "name": name}),
					(
						"POST",
						"/api/method/frappe.desk.form.save.savedocs",
						{"doc": json.dumps({**doc, "name": name}), "action": "Save"},
					),
				):
					with self.subTest(doctype=doctype, verb=verb, path=path, admin=user == ana):
						answer = utils.request(verb, path, headers=headers, json=body)
						self.assertGreaterEqual(answer.status_code, 400, answer.text[:300])
						self.assertNotIn(ana if user == bob else bob, answer.text)
		frappe.db.rollback()
		self.assertEqual(everything(), before)

	def test_a_system_manager_fixes_the_roles_in_desk(self):
		ana, bob = self.admin(), self.member("bob")
		stranger = self.existing_user("stranger")
		manager = self.system_manager()
		with set_user(manager):
			doc = frappe.get_doc(organisation_people.ORGANISATION, self.domain)
			doc.set("admins", [{"user": bob}])
			doc.save()
			doc.append("admins", {"user": stranger})
			self.assert_refused("has no confirmed email at", call=doc.save)
			doc.reload()
			doc.append("admins", {"user": bob})
			self.assert_refused("Someone is listed twice.", call=doc.save)
			self.assertRaises(
				frappe.ValidationError,
				frappe.get_doc({"doctype": organisation_people.ORGANISATION, "domain": "gmail.com"}).insert,
			)
			self.assertRaises(
				frappe.PermissionError,
				frappe.get_doc(
					{
						"doctype": organisation_people.LOG,
						"domain": "x",
						"action": "Removed",
						"person": "x",
						"done_by": "x",
					}
				).insert,
			)
		self.assertEqual(organisation_people.admins(self.domain), [bob])
		self.assertEqual(
			{(action, who.split("@")[0], by) for action, who, by in self.log()[1:]},
			{("Made admin", "bob", manager), ("No longer admin", "ana", manager)},
		)
		self.assertFalse(self.overview(ana)["is_admin"])


class TestMigration(PeopleCase):
	def test_a_site_with_confirmed_emails_has_members_and_no_admin(self):
		"""Rows as the last release left them: nothing else is needed for the panel to work."""
		user = self.existing_user("before")
		frappe.get_doc(
			{
				"doctype": organisation.CONFIRMED,
				"email": self.work_address("before"),
				"user": user,
				"source": organisation.CODE,
			}
		).insert(ignore_permissions=True)
		seen = self.overview(user)
		self.assertEqual((seen["admins"], seen["is_admin"], seen["members"]["everyone"]), (0, False, 1))
		self.assertFalse(frappe.db.exists(organisation_people.ORGANISATION, self.domain))
		self.assertEqual(github_sign_in.PROVIDER, "github")


class TestJoin(PeopleCase):
	def test_what_each_person_is_told(self):
		ana, out, new = self.admin(), self.member("out"), self.existing_user("new")
		self.remove(ana, "out")

		def told(user: str) -> tuple:
			found = self.call(user, join.status, self.domain.upper())
			return found["state"], found["name"], found["message"], found["redirect"]

		self.assertEqual(told(new), ("outside", self.name, "", ""))
		self.assertEqual(
			told(out), ("removed", self.name, f"You were removed from {self.name}. {REMOVED_LINE}", "")
		)
		self.assertEqual(told(ana), ("member", self.name, "", "/"), "nothing is shared yet")
		self.share(ana)
		self.assertEqual(told(ana)[3], "/organisation")

	def test_it_says_the_same_whether_or_not_anyone_is_there(self):
		self.member("ana")
		new = self.existing_user("new")
		empty = f"nobody-{self.domain}"
		here, there = (self.call(new, join.status, domain) for domain in (self.domain, empty))
		self.assertEqual(
			{k: v for k, v in here.items() if k not in ("domain", "name")},
			{k: v for k, v in there.items() if k not in ("domain", "name")},
		)

	def test_only_a_real_domain_has_a_page(self):
		self.assertEqual(join.domain_in("/join/Frappe.IO/"), "frappe.io")
		for path in (
			"/join/",
			"/join/gmail.com",
			"/join/yahoo.co.uk",
			"/join/localhost",
			"/join//evil.example",
			"/join/evil.example/x",
			"/join/../settings",
			"/join/a@b.com",
			"/join/fr\u00e4ppe.io",
			"/join/frappe.io\n",
			"/join/frappe.io?x=1",
			"/join/-frappe.io",
			"/join/" + "a." * 200 + "io",
			"/feed",
		):
			with self.subTest(path=path):
				self.assertIsNone(join.domain_in(path))

	def test_an_address_with_its_own_account_says_so_after_the_code(self):
		new = self.existing_user("new")
		other = self.member("other")
		frappe.db.commit()
		self.assert_refused(
			"already has its own Sketch account",
			work_email.EmailHasAccountError,
			lambda: self.confirm_as(new, self.work_address("other")),
		)
		self.assertTrue(organisation.includes(self.domain, other))


class TestJoinPage(PeopleCase):
	"""The link itself, over HTTP."""

	def setUp(self):
		super().setUp()
		utils.require_webserver()

	def get(self, path: str, sid: str = "", cookie: str = ""):
		parts = [f"sid={sid}"] if sid else []
		parts += [cookie] if cookie else []
		return utils.request("GET", path, headers={"Cookie": "; ".join(parts)} if parts else {})

	def test_a_guest_signs_in_on_a_page_worded_for_it(self):
		answer = self.get(f"/join/{self.domain.upper()}/?next=https://evil.example")
		self.assertEqual(answer.status_code, 302)
		self.assertTrue(answer.headers["Location"].endswith("/login"), answer.headers["Location"])
		cookie = answer.cookies.get("sketch_after_login")
		self.assertEqual(frappe.utils.cstr(cookie).replace("%2F", "/").strip('"'), f"/join/{self.domain}")

		page = self.get("/login", cookie=f"sketch_after_login={cookie}").text
		self.assertIn(f"Join {self.name} on Sketch", page)
		self.assertIn(f"Sign in with your @{self.domain} email", page)
		self.assertNotIn("evil.example", page)

	def test_the_page_is_the_same_for_a_domain_nobody_is_at(self):
		self.member("ana")
		frappe.db.commit()
		empty = f"nobody-{self.domain}"

		def page(domain: str) -> str:
			html = self.get("/login", cookie=f"sketch_after_login=%2Fjoin%2F{domain}").text
			body = html[html.index('<main class="auth">') : html.index("</main>")]
			return body.replace(domain, "D").replace(organisation.name_of(domain), "N")

		self.assertEqual(page(self.domain), page(empty))

	def test_a_bad_domain_is_the_ordinary_not_found_page(self):
		for domain in (
			"gmail.com",
			"localhost",
			"a%40b.com",
			"%2F%2Fevil.example",
			"fr%C3%A4ppe.io",
			"x%0d%0ay.com",
		):
			with self.subTest(domain=domain):
				answer = self.get(f"/join/{domain}")
				self.assertEqual(answer.status_code, 404)
				self.assertNotIn("sketch_after_login", answer.cookies)

	def test_a_cookie_somebody_wrote_words_nothing(self):
		for path in ("/join/gmail.com", "/join/%3Cscript%3E.com", "//evil.example/join/x.com"):
			page = self.get("/login", cookie=f"sketch_after_login={path.replace('/', '%2F')}").text
			self.assertIn("Sign in to Sketch", page)

	def test_signed_in_it_opens_and_the_username_step_comes_first(self):
		user = self.existing_user("new")
		sid, _csrf = open_session(user)
		self.addCleanup(delete_session, sid)
		self.assertEqual(self.get(f"/join/{self.domain}", sid).status_code, 200)

		frappe.db.set_value("User", user, "sketch_needs_welcome", 1)
		frappe.db.commit()
		answer = self.get(f"/join/{self.domain}", sid)
		self.assertEqual(answer.status_code, 302)
		self.assertTrue(answer.headers["Location"].endswith("/welcome"))
		self.assertIn(self.domain, answer.cookies.get("sketch_after_login"))
