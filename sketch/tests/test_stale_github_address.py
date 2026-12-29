# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A work address that GitHub still lists for somebody who has left the company.

GitHub verified it once and never asks again. So it opens nothing of the company's, and nothing of the person who has
that mailbox now. A code sent there does.
"""

import frappe

from sketch import organisation, organisation_people, personal_email, sign_in, welcome
from sketch.tests import utils
from sketch.tests.test_organisation_people import SharedCase


class TestStaleGithubAddress(SharedCase):
	def setUp(self):
		super().setUp()
		self.stale = self.work_address("left")

	def private(self) -> str:
		return f"{utils.PREFIX}-left-{frappe.generate_hash(length=6)}@gmail.com"

	def github(self, *emails: str, user: str = "") -> str:
		"""Past the username step too, so nothing is closed for that reason."""
		found = super().github(*emails, user=user)
		frappe.db.set_value("User", found, welcome.FIELD, 0)
		return found

	def by_code(self, email: str) -> str:
		"""Sign in with a code sent to `email`. Returns the account."""
		frappe.set_user("Guest")
		frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(email)))
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		return self.signed_in()

	def assert_nothing(self, user: str) -> None:
		found = self.ways_in(user)
		self.assertEqual(found, dict.fromkeys(found, False))
		self.assertIsNone(self.overview(user))
		self.assertEqual(organisation.count(self.domain), 2, "ana and bob")
		members = self.overview(self.ana)["members"]
		self.assertEqual((members["everyone"], len(members["rows"])), (2, 2))

	def test_it_makes_nobody_a_member_whether_or_not_they_sign_in_with_it(self):
		for addresses in ((self.private(), self.stale), (self.stale,)):
			with self.subTest(primary=personal_email.domain_of(addresses[0])):
				leaver = self.github(*addresses)
				self.assert_nothing(leaver)
				self.assertFalse(organisation.removed_from(self.domain, leaver), "nobody removed them")
				self.assertEqual(organisation.unproved(leaver), [self.stale])

	def test_it_makes_nobody_an_admin(self):
		"""Of a company that has none yet, where any member may become it."""
		other = self.another_domain()
		leaver = self.github(self.private(), f"left@{other}")
		self.assertRaises(frappe.PermissionError, self.call, leaver, organisation_people.become_admin, other)
		self.assertEqual(organisation_people.admins(other), [])

	def test_nor_is_somebody_else_made_admin_by_it(self):
		self.github(self.work_address("bob"), self.stale, user=self.bob)
		self.assertRaises(
			frappe.DoesNotExistError, self.at, self.ana, organisation_people.make_admin, self.stale
		)

	def test_the_same_person_with_a_code_is_in(self):
		leaver = self.github(self.private(), self.stale)
		self.assertEqual(self.confirm_as(leaver, self.stale), {"email": self.stale, "domain": self.domain})
		self.assert_in(leaver)
		self.at(self.ana, organisation_people.make_admin, self.stale)
		self.assertIn(leaver, organisation_people.admins(self.domain))
		self.assertEqual(organisation.unproved(leaver), [])

	def test_it_does_not_open_the_account_of_the_mailboxs_owner(self):
		owner = self.existing_user("owner")
		organisation.confirm(owner, self.stale, organisation.CODE)
		leaver = self.github(self.stale)
		self.assertNotEqual(leaver, owner)
		found = self.ways_in(leaver)
		self.assertEqual(found, dict.fromkeys(found, False))
		self.assertEqual(organisation.unproved(leaver), [], "it is the owner's, so it is not offered either")
		self.assertEqual(self.by_code(self.stale), owner, "a code still opens the owner's")

	def test_the_owner_takes_it_over_with_a_code(self):
		"""The leaver only has it listed, or signs in with it: neither keeps it from its owner."""
		for addresses in ((self.private(), self.stale), (self.stale,)):
			with self.subTest(primary=personal_email.domain_of(addresses[0])):
				leaver, owner = self.github(*addresses), self.existing_user("owner")
				self.confirm_as(owner, self.stale)
				self.assert_in(owner)
				self.assertEqual(self.by_code(self.stale), owner)
				self.assertFalse(organisation.includes(self.domain, leaver))

				# GitHub goes on naming it, and it changes nothing.
				self.assertFalse(organisation.confirm(leaver, self.stale, organisation.GITHUB))
				self.assert_in(owner)
				frappe.db.delete(organisation.CONFIRMED, {"name": self.stale})
				frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(self.stale)))

	def test_the_owner_who_signs_in_with_a_code_gets_an_account_of_their_own(self):
		leaver = self.github(self.private(), self.stale)
		self.addCleanup(self.drop_account_at, self.stale)
		owner = self.by_code(self.stale)
		self.assertEqual(owner, self.stale)
		frappe.db.set_value("User", owner, welcome.FIELD, 0)
		self.assert_in(owner)
		self.assertFalse(organisation.includes(self.domain, leaver))

	def test_two_who_prove_it_at_once_and_the_first_has_it(self):
		self.github(self.private(), self.stale)
		one, two = self.existing_user("one"), self.existing_user("two")
		results = self.together(
			*((user, organisation.confirm, user, self.stale, organisation.CODE) for user in (one, two))
		)
		self.assertEqual(sorted(results), [False, True])
		self.assertEqual(organisation.account_of(self.stale), one if results[0] else two)

	def test_removing_somebody_takes_no_colleague_out_by_it(self):
		"""Bob had cal's mailbox before cal did."""
		cal = self.member("cal")
		self.github(self.work_address("bob"), self.work_address("cal+old"), user=self.bob)
		self.remove(self.ana, "bob")
		self.assert_out(self.bob)
		self.assert_in(cal)

	def test_whoever_is_given_the_mailbox_after_a_removal_is_in(self):
		"""GitHub alone named it for the person who was removed: in its list, or as what they sign in with."""
		for label, signs_in_with_it in (("one", False), ("two", True)):
			with self.subTest(signs_in_with_it=signs_in_with_it):
				stale, proved = self.work_address(f"left-{label}"), self.work_address(f"eve-{label}")
				eve = self.github(*((stale,) if signs_in_with_it else (self.private(), stale)))
				self.confirm_as(eve, proved)
				self.assert_in(eve)
				self.remove(self.ana, f"eve-{label}")
				self.assert_out(eve)
				frappe.set_user("Administrator")
				self.assertEqual(frappe.get_all(organisation.REMOVED, {"user": eve}, pluck="email"), [proved])

				hired = self.existing_user("hired")
				self.assertTrue(organisation.confirm(hired, stale, organisation.CODE))
				self.assert_in(hired)
				self.assert_out(eve)

	def test_colleagues_never_read_it(self):
		"""An admin is named by the address they proved, in the log and to the people they invite."""
		self.github(self.work_address("ana"), self.work_address("aa"), user=self.ana)
		self.remove(self.ana, "bob")
		self.assertEqual(self.log()[-1], ("Removed", self.work_address("bob"), self.work_address("ana")))
