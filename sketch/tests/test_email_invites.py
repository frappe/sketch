# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Inviting by email (`sketch.email_invites`): only the proved address gets in, and the owner learns nothing about it."""

from unittest.mock import patch

import frappe
from frappe.tests import set_user

from sketch import (
	access,
	account,
	api,
	comments,
	email_invites,
	organisation,
	sharing,
	sign_in,
	viewer_api,
	welcome,
)
from sketch.mcp import tools
from sketch.tests import utils
from sketch.tests.test_comments import ANCHOR
from sketch.tests.test_organisation import OrganisationCase
from sketch.viewer import SketchViewerRenderer

SLUG = "d2t-by-email"
FILES = {"src/App.vue": "<template><p>by email</p></template>\n"}
WAITING_KEYS = {"username", "full_name", "user_image", "email"}


class InviteCase(OrganisationCase):
	def setUp(self):
		super().setUp()
		utils.require_runtime()
		self.owner = self.existing_user("owner")
		self.guest = self.existing_user("guest")
		self.doc = utils.make_prototype(self.owner, SLUG, files=FILES)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		self.email = self.work_address("cole")

	def invite(self, who: str) -> dict:
		with set_user(self.owner):
			return api.invite_editor(SLUG, who)

	def remove(self, who: str) -> dict:
		with set_user(self.owner):
			return api.remove_editor(SLUG, who)

	def state(self) -> dict:
		with set_user(self.owner):
			return api.share_info(SLUG)

	def set_level(self, level: str) -> dict:
		with set_user(self.owner):
			return api.set_access(SLUG, level)

	def prove(self, user: str, email: str | None = None) -> None:
		organisation.confirm(user, email or self.email, organisation.CODE)

	def renderer(self) -> SketchViewerRenderer:
		return SketchViewerRenderer(path=f"u/{utils.username_of(self.owner)}/{SLUG}")

	def open_as(self, user: str) -> bool:
		"""Load the Viewer page as this person. True when it opened."""
		renderer = self.renderer()
		with set_user(user):
			return renderer.can_render() and renderer.render().status_code == 200

	def reach(self, user: str) -> dict[str, bool]:
		"""Every way in that an invited editor has."""
		username, ref = utils.username_of(self.owner), f"{utils.username_of(self.owner)}/{SLUG}"
		with set_user(user):
			listed = tools.call_tool("list_prototypes", {})["structuredContent"]["prototypes"]
			return {
				"view": sharing.can_view(self.doc.name, user),
				"role": sharing.role_of(self.doc.name, user) == "editor",
				"comment": self._allowed(
					lambda: viewer_api.comment_add(self.doc.name, frappe.as_json(ANCHOR), "hello")
				),
				"files": self._allowed(lambda: api.list_prototype_files(SLUG, username)),
				"shared tab": [row["slug"] for row in api.shared_prototypes()] == [SLUG],
				"list_prototypes": [row["slug"] for row in listed] == [ref],
				"agent": not tools.call_tool("list_files", {"prototype": ref})["isError"],
			}

	def _allowed(self, call) -> bool:
		try:
			call()
		except (frappe.DoesNotExistError, frappe.PermissionError):
			return False
		return True

	def assert_reach(self, user: str, expected: bool) -> None:
		self.assertEqual(self.reach(user), dict.fromkeys(self.reach(user), expected))


class TestWhoGetsIn(InviteCase):
	def test_an_unproved_address_gives_nothing(self):
		"""In the profile, in the login name, or near a proved one: none of them is proof."""
		frappe.db.set_value("User", self.guest, "email", self.email)
		self.prove(self.guest, self.work_address("not-cole"))
		self.invite(self.email)
		self.invite(self.guest)

		self.assert_reach(self.guest, False)
		self.assertFalse(self.open_as(self.guest))
		self.assertEqual(len(self.state()["editors"]), 2)
		self.assertEqual(frappe.db.count(sharing.EDITOR, {"prototype": self.doc.name}), 0)

	def test_a_guest_gets_nothing(self):
		self.invite(self.email)
		self.assertFalse(sharing.can_view(self.doc.name, "Guest"))
		self.assertEqual(organisation.addresses("Guest"), set())

	def test_a_proved_address_is_an_editor_before_and_after_it_opens(self):
		self.invite(self.email)
		self.assert_reach(self.guest, False)
		self.prove(self.guest)

		self.assertTrue(sharing.is_editor(self.doc.name, self.guest))
		with set_user(self.guest):
			self.assertEqual([row["slug"] for row in api.shared_prototypes()], [SLUG])
		self.assertEqual(self.state()["editors"][0]["email"], self.email, "listing it is not opening it")

		self.assertTrue(self.open_as(self.guest))
		self.assert_reach(self.guest, True)

	def test_proof_that_comes_first_works_too(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.assert_reach(self.guest, True)

	def test_a_personal_address_works_and_is_still_no_organisation(self):
		email = f"cole.{frappe.generate_hash(length=8)}@gmail.com"
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"name": email})
		self.invite(email)
		self.assert_reach(self.guest, False)

		self.assertFalse(organisation.confirm(self.guest, email, organisation.CODE))
		self.assert_reach(self.guest, True)
		self.assertIsNone(organisation.of(self.guest))
		self.assertFalse(organisation.includes("gmail.com", self.guest))
		self.assertIsNone(organisation.account_of(email), "it never signs in to the account")

	def test_a_personal_address_stays_with_the_first_to_prove_it(self):
		email = f"cole.{frappe.generate_hash(length=8)}@gmail.com"
		other = self.existing_user("second")
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"name": email})
		organisation.confirm(self.guest, email, organisation.CODE)
		organisation.confirm(other, email, "GitHub")
		self.assertEqual(organisation.addresses(self.guest), {email})
		self.assertEqual(organisation.addresses(other), set())

	def test_a_work_address_github_names_waits_for_a_code(self):
		"""GitHub may still name it for the person who had it before. The page that stays shut offers the code."""
		organisation.confirm(self.guest, self.work_address("now"), organisation.CODE)
		organisation.confirm(self.guest, self.email, organisation.GITHUB)
		self.invite(self.email)
		self.assert_reach(self.guest, False)
		self.assertFalse(self.open_as(self.guest))
		with set_user(self.guest):
			self.assertTrue(self.renderer().closed_payload("")["offers_work_email"])

		self.confirm_as(self.guest, self.email)
		self.assertTrue(self.open_as(self.guest))
		self.assert_reach(self.guest, True)
		with set_user(self.guest):
			self.assertFalse(self.renderer().closed_payload("")["offers_work_email"])

	def test_a_personal_address_github_names_is_enough(self):
		email = f"cole.{frappe.generate_hash(length=8)}@gmail.com"
		self.addCleanup(frappe.db.delete, organisation.CONFIRMED, {"name": email})
		self.invite(email)
		organisation.confirm(self.guest, email, organisation.GITHUB)
		self.assert_reach(self.guest, True)

	def test_deleting_an_account_leaves_the_invites_of_an_address_github_named(self):
		"""It may be the new owner's of that mailbox."""
		self.invite(self.email)
		organisation.confirm(self.guest, self.email, organisation.GITHUB)
		with set_user("Administrator"):
			utils.drop_user(self.guest)
		self.assertEqual(frappe.db.count(email_invites.INVITE, {"email": self.email}), 1)

	def test_signing_up_later_with_the_address_is_enough(self):
		email = self.new_address("later")
		self.invite(email)

		frappe.set_user("Guest")
		sign_in.send_code(email)
		sign_in.verify_code(email, self.sent[email])
		user = self.signed_in()
		self.assertTrue(sharing.is_editor(self.doc.name, user))
		self.assertEqual(sharing.shared_with(user), [self.doc.name])

	def test_confirming_it_as_a_work_email_is_enough(self):
		self.invite(self.email)
		self.assertFalse(self.open_as(self.guest))
		self.confirm_as(self.guest, self.email)
		self.assertTrue(self.open_as(self.guest))

	def test_an_invited_address_does_not_open_another_prototype(self):
		other = utils.make_prototype(self.owner, "d2t-by-email-2", files=FILES)
		self.addCleanup(utils.drop_prototype, other.name)
		self.prove(self.guest)
		self.invite(self.email)
		self.assertFalse(sharing.can_view(other.name, self.guest))

	def test_it_holds_at_every_level(self):
		self.prove(self.guest)
		self.prove(self.owner, f"o@owners-{self.domain}")
		self.invite(self.email)
		for level in access.LEVELS:
			with self.subTest(level=level):
				invited = self.set_level(level)["editors"]
				self.assertEqual([p["full_name"] for p in invited], [self.email])
				self.assertEqual(sharing.role_of(self.doc.name, self.guest), "editor")
				self.assertTrue(sharing.can_take(self.doc.name, self.guest), "an editor can fork it")


class TestWhatTheOwnerLearns(InviteCase):
	def test_the_answer_is_the_same_with_and_without_an_account(self):
		"""Unknown, known but unproved, and proved by somebody who can already open it: one answer."""
		known, proved = self.guest, self.email
		self.prove(self.guest)
		nobody = self.work_address("nobody")

		def told(email: str) -> list[str]:
			answers = [self.invite(email), self.state()]
			with set_user(self.owner):
				answers.append(next(row for row in api.list_prototypes() if row["slug"] == SLUG))
				answers.append(account.preview(self.owner))
			with self.assertRaises(frappe.ValidationError) as twice:
				self.invite(email)
			answers += [str(twice.exception), self.remove(email)]
			return [frappe.as_json(answer).replace(email, "ADDRESS") for answer in answers]

		first = told(nobody)
		self.assertEqual(told(known), first)
		self.assertEqual(told(proved), first)

	def test_the_row_waits_until_the_person_opens_it_and_then_it_is_them(self):
		self.prove(self.guest)
		before = self.existing_user("before")
		self.invite(utils.username_of(before))
		row = self.invite(self.email)["editors"][-1]
		self.assertEqual(
			row, {"username": "", "full_name": self.email, "user_image": "", "email": self.email}
		)
		after = self.existing_user("after")
		self.invite(utils.username_of(after))

		self.assertTrue(self.open_as(self.guest))
		people = self.state()["editors"]
		self.assertEqual(
			[p["username"] for p in people],
			[utils.username_of(user) for user in (before, self.guest, after)],
			"in its place, not at the end",
		)
		self.assertNotIn("email", people[1])
		self.assertNotIn(self.email, frappe.as_json(people))
		self.assertEqual(frappe.db.count(email_invites.INVITE, {"prototype": self.doc.name}), 0)

	def test_an_agent_opens_it_too(self):
		self.prove(self.guest)
		self.invite(self.email)
		with set_user(self.guest):
			tools.call_tool("list_files", {"prototype": f"{utils.username_of(self.owner)}/{SLUG}"})
		self.assertEqual(self.state()["editors"][0]["username"], utils.username_of(self.guest))

	def test_nobody_is_named_before_they_pick_a_username(self):
		"""An agent can work before its person has finished /welcome, and the username they have by then is made up."""
		self.prove(self.guest)
		waiting = self.invite(self.email)["editors"]
		frappe.db.set_value("User", self.guest, welcome.FIELD, 1)
		ref = f"{utils.username_of(self.owner)}/{SLUG}"
		with set_user(self.guest):
			self.assertFalse(tools.call_tool("list_files", {"prototype": ref})["isError"])
		self.assertEqual(self.state()["editors"], waiting)
		self.assertFalse(frappe.db.exists(sharing.EDITOR, {"prototype": self.doc.name, "user": self.guest}))

		frappe.db.set_value("User", self.guest, welcome.FIELD, 0)
		self.assertTrue(self.open_as(self.guest))
		self.assertEqual([p["username"] for p in self.state()["editors"]], [utils.username_of(self.guest)])

	def test_searching_by_an_address_finds_nobody(self):
		frappe.db.set_value("User", self.guest, "full_name", self.email)
		self.prove(self.guest)
		self.prove(self.owner, self.work_address("owner"))
		with set_user(self.owner):
			found = api.search_people(SLUG, utils.username_of(self.guest))
			self.assertEqual(len(found), 1, "a colleague is found by username")
			for query in (self.email, self.guest, self.email[:7], "cole@", f"@{self.email}"):
				with self.subTest(query=query):
					self.assertEqual(api.search_people(SLUG, query), [])

	def test_someone_who_commented_and_is_invited_by_email_is_not_named(self):
		"""Taking them off "would lose access" would say whose the address is."""
		self.set_level(access.PUBLIC)
		self.prove(self.guest)
		with set_user(self.guest):
			viewer_api.comment_add(self.doc.name, frappe.as_json(ANCHOR), "hello")
		before = self.state()["commenters"]
		self.assertEqual([p["username"] for p in before], [utils.username_of(self.guest)])

		self.assertEqual(self.invite(self.email)["commenters"], before)
		self.open_as(self.guest)
		self.assertEqual(self.state()["commenters"], [], "an editor like any other now")


class TestPrivacy(InviteCase):
	def test_only_the_owner_sees_the_address(self):
		editor = self.existing_user("editor")
		self.invite(utils.username_of(editor))
		self.invite(self.email)
		self.set_level(access.PUBLIC)
		username, name = utils.username_of(self.owner), self.doc.name
		renderer = self.renderer()

		for user in (editor, self.existing_user("reader")):
			with set_user(user):
				self.assertTrue(renderer.can_render())
				seen = [
					renderer.shell_payload(),
					renderer.frame_payload(),
					api.shared_prototypes(),
					api.public_prototypes(),
					api.list_prototype_files(SLUG, username),
					viewer_api.comments_list(name),
					comments.mentionable(name),
					tools.call_tool("list_prototypes", {}),
					tools.call_tool("list_files", {"prototype": f"{username}/{SLUG}"}),
				]
				self.assertNotIn(self.email, frappe.as_json(seen))
				for call in (
					lambda: api.share_info(SLUG),
					lambda: api.invite_editor(SLUG, self.email),
					lambda: api.remove_editor(SLUG, self.email),
				):
					self.assertRaises(frappe.DoesNotExistError, call)

		with set_user(self.owner):
			self.assertNotIn(self.email, frappe.as_json(comments.mentionable(name)))

	def test_a_sketch_user_cannot_read_the_table(self):
		for doctype in (email_invites.INVITE, sharing.EDITOR, organisation.CONFIRMED):
			with self.subTest(doctype=doctype):
				self.assertFalse(frappe.has_permission(doctype, "read", user=self.guest))

	def test_no_copy_of_a_removed_address_is_kept(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.remove(self.email)
		self.invite(self.email)
		self.open_as(self.guest)
		self.remove(utils.username_of(self.guest))
		self.assertFalse(frappe.db.exists("Deleted Document", {"data": ["like", f"%{self.email}%"]}))


class TestRemove(InviteCase):
	def test_removing_the_address_takes_everything(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.assertTrue(sharing.is_editor(self.doc.name, self.guest))
		self.assertEqual(self.remove(self.email)["editors"], [])
		self.assert_reach(self.guest, False)
		self.assertFalse(self.open_as(self.guest))

	def test_removing_the_person_after_they_opened_it_takes_everything(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.open_as(self.guest)
		self.assertEqual(self.remove(utils.username_of(self.guest))["editors"], [])
		self.assert_reach(self.guest, False)

	def test_an_open_dialog_can_still_remove_the_address_they_came_by(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.open_as(self.guest)
		self.assertEqual(self.remove(self.email)["editors"], [])
		self.assert_reach(self.guest, False)

	def test_undo_brings_the_address_back(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.remove(self.email)
		self.assertRaises(frappe.DoesNotExistError, self.remove, self.email)
		self.assertEqual(self.invite(self.email)["editors"][0]["email"], self.email)
		self.assert_reach(self.guest, True)

	def test_invited_both_ways_is_one_row_once_they_open_it(self):
		username = utils.username_of(self.guest)
		self.prove(self.guest)
		self.prove(self.guest, self.work_address("also"))
		for order in ((username, self.email), (self.email, username)):
			with self.subTest(order=order):
				for who in (*order, self.work_address("also")):
					self.invite(who)
				self.assertEqual(len(sharing.shared_with(self.guest)), 1)
				self.open_as(self.guest)
				self.assertEqual([p["username"] for p in self.state()["editors"]], [username])
				self.assertEqual(self.remove(username)["editors"], [])
				self.assert_reach(self.guest, False)

	def test_inviting_the_address_they_came_by_again_adds_nothing(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.open_as(self.guest)
		self.assert_refused("is already an editor", call=lambda: self.invite(self.email))
		self.assertEqual(len(self.state()["editors"]), 1)

	def test_deleting_the_prototype_clears_its_invites(self):
		self.invite(self.email)
		utils.drop_prototype(self.doc.name)
		self.assertFalse(frappe.db.exists(email_invites.INVITE, {"email": self.email}))

	def test_deleting_an_account_clears_the_invites_on_both_sides(self):
		self.prove(self.guest)
		self.invite(self.email)
		self.invite(self.work_address("nobody"))
		frappe.set_user("Administrator")
		utils.drop_user(self.guest)
		self.assertEqual([p["full_name"] for p in self.state()["editors"]], [self.work_address("nobody")])

		with set_user(self.owner):
			preview = account.preview(self.owner)
		self.assertEqual((preview["shared_prototypes"], preview["shared_people"]), (1, 1))
		utils.drop_user(self.owner)
		self.assertEqual(frappe.db.count(email_invites.INVITE, {"email": ["like", f"%{self.domain}"]}), 0)


class TestWhatIsTyped(InviteCase):
	def test_capitals_and_spaces_are_the_same_address(self):
		row = self.invite(f"  {self.email.upper()} ")["editors"][0]
		self.assertEqual(row["email"], self.email)
		self.assert_refused(
			f"{self.email} is already an editor", call=lambda: self.invite(self.email.title())
		)
		self.prove(self.guest, self.email.title())
		self.assertTrue(sharing.is_editor(self.doc.name, self.guest))
		self.assertEqual(self.remove(f" {self.email.upper()}")["editors"], [])

	def test_the_refusals_read_as_the_dialog_prints_them(self):
		self.prove(self.owner, self.work_address("me"))
		for typed, message in (
			("cole@", "Enter a full email address."),
			("cole@acme", "Enter a full email address."),
			("cole @acme.example", "Enter a full email address."),
			("a@acme.example, b@acme.example", "Enter a full email address."),
			(self.email.replace("e", "\u00e9", 1), "Enter a full email address."),
			(self.email.replace("@", "\x01@"), "Enter a full email address."),
			(self.owner, "That's you"),
			(self.work_address("ME"), "That's you"),
			("nobody-here", "No Sketch user called “nobody-here”. Try their email instead."),
		):
			with self.subTest(typed=typed):
				self.assert_refused(message, call=lambda typed=typed: self.invite(typed))
		self.assertEqual(self.state()["editors"], [])

	def test_people_and_addresses_share_one_cap(self):
		with patch.object(sharing, "MAX_EDITORS", 2):
			self.invite(self.email)
			self.invite(utils.username_of(self.guest))
			for who in (self.work_address("third"), utils.username_of(self.existing_user("third"))):
				with self.subTest(who=who):
					self.assert_refused("shared with 2 people at most", call=lambda who=who: self.invite(who))
		self.assertEqual(len(self.state()["editors"]), 2)
