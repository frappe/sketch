# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The secret of "Anyone with the link" (`sketch.share_link`): which one opens the door, and where it never goes."""

import base64

import frappe
from frappe.tests import IntegrationTestCase, set_user

from sketch import access, api, share_link
from sketch.tests import utils

PATH = "/u/d2tlinkowner/d2t-link"
FRAME = f"{PATH}?frame=1"


class TestShareLink(IntegrationTestCase):
	def setUp(self):
		utils.require_runtime()
		utils.require_webserver()
		self.owner = utils.make_user("link-owner", "d2tlinkowner")
		self.addCleanup(utils.drop_user, self.owner)
		self.doc = utils.make_prototype(
			self.owner,
			"d2t-link",
			files={"src/App.vue": "<template><p>x</p></template>\n"},
			access=access.LINK,
		)
		self.addCleanup(utils.drop_prototype, self.doc.name)

	def set_level(self, level: str) -> str | None:
		with set_user(self.owner):
			doc = frappe.get_doc("Sketch Prototype", self.doc.name)
			access.set_level(doc, level)
		frappe.db.commit()
		return doc.link_key

	def open_link(self, key: str):
		return utils.request("GET", f"{PATH}?key={key}")

	def test_the_secret_has_at_least_128_bits_and_is_new_every_time(self):
		keys = {share_link.new_key() for _ in range(50)}
		self.assertEqual(len(keys), 50)
		for key in keys:
			self.assertGreaterEqual(len(base64.urlsafe_b64decode(key + "==")) * 8, 128)

	def refused(self, answer) -> None:
		"""Signed out, a page that will not open goes to /login, the same as one that is not there."""
		self.assertEqual((answer.status_code, answer.headers["Location"]), (302, "/login"))
		self.assertFalse([name for name in answer.cookies.keys() if name.startswith(share_link.COOKIE)])

	def test_a_missing_wrong_or_nearly_right_secret_answers_like_a_prototype_that_is_not_there(self):
		key = self.doc.link_key
		for query in (
			"",
			"?key=",
			"?key=wrong",
			f"?key={key[:-1]}",
			f"?key={key}x",
			f"?key={key.swapcase()}",
			"?key=%C3%A9",
		):
			with self.subTest(query=query):
				answer, nothing = (
					utils.request("GET", PATH + query),
					utils.request("GET", f"{PATH}-no{query}"),
				)
				self.refused(answer)
				self.refused(nothing)
				self.assertEqual(set(answer.headers), set(nothing.headers))
				self.assertEqual(answer.text, nothing.text)
				# What sign-in brings them back to: the page, and never a secret, dead or guessed.
				self.assertIn("d2t-link", answer.cookies["sketch_after_login"])
				self.assertNotIn("key", answer.cookies["sketch_after_login"])

	def test_the_right_secret_opens_the_page_and_then_everything_it_loads(self):
		opened = self.open_link(self.doc.link_key)
		self.assertEqual(opened.status_code, 200)
		self.assertEqual(utils.request("GET", FRAME, cookies=opened.cookies).status_code, 200)
		self.assertEqual(utils.request("GET", FRAME).status_code, 404)

	def test_only_the_shell_takes_the_secret(self):
		"""The frame's address is the one the prototype's own code can read."""
		self.assertEqual(utils.request("GET", f"{FRAME}&key={self.doc.link_key}").status_code, 404)

	def test_the_cookie_is_closed_to_scripts_and_does_not_hold_the_secret(self):
		answer = self.open_link(self.doc.link_key)
		cookie = next(
			one for one in answer.headers["Set-Cookie"].split("sketch_link_")[1:] if self.doc.name in one
		)
		self.assertIn("HttpOnly", cookie)
		self.assertIn("SameSite=Lax", cookie)
		self.assertNotIn(self.doc.link_key, cookie)

	def test_neither_the_frame_nor_its_address_holds_the_secret(self):
		opened = self.open_link(self.doc.link_key)
		self.assertNotIn(self.doc.link_key, utils.shell_slot(opened.text)["frame_src"])
		self.assertNotIn(self.doc.link_key, utils.request("GET", FRAME, cookies=opened.cookies).text)

	def test_leaving_the_level_ends_the_link_and_coming_back_makes_a_new_one(self):
		old = self.doc.link_key
		opened = self.open_link(old)
		for level in (access.INVITED, access.LINK):
			new = self.set_level(level)
			with self.subTest(level=level):
				self.assertNotEqual(new, old)
				self.refused(self.open_link(old))
				self.assertEqual(utils.request("GET", FRAME, cookies=opened.cookies).status_code, 404)
		self.assertEqual(self.open_link(new).status_code, 200)

	def test_choosing_the_level_again_or_renaming_keeps_the_link(self):
		self.assertEqual(self.set_level(access.LINK), self.doc.link_key)
		with set_user(self.owner):
			api.rename_prototype(self.doc.slug, "d2t link renamed")
			self.assertIn(self.doc.link_key, api.share_info(self.doc.slug)["public_url"])

	def test_nobody_can_choose_the_secret_or_the_domain(self):
		with set_user(self.owner):
			doc = frappe.get_doc("Sketch Prototype", self.doc.name)
			doc.update({"link_key": "guessable", "access_domain": "victim.example"})
			doc.save()
		self.assertEqual((doc.link_key, doc.access_domain), (self.doc.link_key, None))

	def test_one_prototypes_link_does_not_open_another(self):
		other = utils.make_prototype(self.owner, "d2t-link-two", access=access.LINK)
		self.addCleanup(utils.drop_prototype, other.name)
		opened = self.open_link(self.doc.link_key)
		self.refused(utils.request("GET", "/u/d2tlinkowner/d2t-link-two", cookies=opened.cookies))
		forged = {share_link.COOKIE + other.name: opened.cookies[share_link.COOKIE + self.doc.name]}
		self.refused(utils.request("GET", "/u/d2tlinkowner/d2t-link-two", cookies=forged))

	def test_the_way_in_survives_signing_in(self):
		from sketch.tests.test_mcp_token_only import open_session

		visitor = utils.make_user("link-signs-in", "d2tlinksignsin")
		self.addCleanup(utils.drop_user, visitor)
		cookies = {**self.open_link(self.doc.link_key).cookies.get_dict(), "sid": open_session(visitor)}
		self.assertEqual(utils.request("GET", PATH, cookies=cookies).status_code, 200)
		self.assertEqual(utils.request("GET", PATH, cookies={"sid": cookies["sid"]}).status_code, 404)

	def test_signing_in_to_comment_drops_the_secret_and_keeps_the_rest(self):
		back = f"{PATH}?key={self.doc.link_key}&canvas=1&commenting=1#/deals"
		answer = utils.request("GET", "/api/method/sketch.api.sign_in_to_comment", params={"back": back})
		self.assertNotIn(self.doc.link_key, str(answer.headers))
		self.assertEqual(share_link.without_key(back), f"{PATH}?canvas=1&commenting=1#/deals")
		self.assertEqual(share_link.without_key("/u/a/b?x"), "/u/a/b?x")

	def test_a_new_account_sent_to_pick_a_username_keeps_the_way_in_but_not_the_secret(self):
		from sketch import welcome
		from sketch.tests.test_mcp_token_only import open_session

		visitor = utils.make_user("link-visitor", "d2tlinkvisitor")
		self.addCleanup(utils.drop_user, visitor)
		sid = open_session(visitor)
		frappe.db.set_value("User", visitor, welcome.FIELD, 1)
		frappe.db.commit()

		held = utils.request("GET", f"{PATH}?key={self.doc.link_key}&canvas=1", cookies={"sid": sid})
		self.assertEqual((held.status_code, held.headers["Location"]), (302, welcome.PATH))
		self.assertNotIn(self.doc.link_key, str(held.headers))
		self.assertIn("canvas", held.cookies["sketch_after_login"])

		frappe.db.set_value("User", visitor, welcome.FIELD, 0)
		frappe.db.commit()
		cookies = {"sid": sid, **{k: v for k, v in held.cookies.items() if k.startswith(share_link.COOKIE)}}
		self.assertEqual(utils.request("GET", PATH, cookies=cookies).status_code, 200)
