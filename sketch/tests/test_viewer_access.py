# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Who the Viewer serves, and what a stranger learns from the answer.

Three rules, the last two from spec 6.3 and 6.5:

- **Signed out, a page goes to /login and back.** An invited person may only
  need to sign in. The frame and a signed URL are not a person's page: 404.
- **404, never 403.** A private Prototype and a Prototype that does not exist
  must answer the same, signed in or out. A 403 confirms the URL exists, which
  is the one fact the owner did not share.
- **A bad signature falls through.** It is not an error. A stale link to a
  public Prototype still works, and a stale link to a private one answers 404.

Most HTTP cases arrive as strangers. Cache cases run with developer mode off, as production does.
"""

from unittest.mock import patch
from urllib.parse import unquote

import frappe
from frappe.tests import IntegrationTestCase, set_user
from frappe.utils import set_request
from frappe.website.serve import get_response

from sketch import sharing, signature
from sketch.tests import utils
from sketch.www.sketch import AFTER_LOGIN_COOKIE

#: Facts only the owner holds. Neither may appear in a refusal.
SECRET_TITLE = "D2T Confidential Roadmap"
SECRET_MARK = "d2t-secret-marker-string"
SECRET_FILES = {"src/App.vue": f"<template><h1>{SECRET_MARK}</h1></template>\n"}


class TestViewerAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.user = utils.make_user("access", "d2taccess")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.username = utils.username_of(cls.user)

		files = {"src/App.vue": "<template><h1>hello</h1></template>\n"}
		cls.private = utils.make_prototype(
			cls.user, "d2t-private", files=SECRET_FILES, is_public=False, title=SECRET_TITLE
		)
		cls.addClassCleanup(utils.drop_prototype, cls.private.name)
		cls.public = utils.make_prototype(cls.user, "d2t-public", files=files, is_public=True)
		cls.addClassCleanup(utils.drop_prototype, cls.public.name)

	def setUp(self):
		utils.require_webserver()

	def get(self, path: str):
		return utils.request("GET", path)

	def wanted(self, response) -> str:
		"""The page sign-in brings this visitor back to."""
		return unquote(response.cookies.get(AFTER_LOGIN_COOKIE) or "")

	# ------------------------------------------- signed out: /login, and back

	def test_signed_out_goes_to_login_and_the_wanted_page_is_remembered(self):
		"""An invited person who is signed out used to read "Page not found", with no way on."""
		for path in ("d2t-private", "d2t-private/", "d2t-private?theme=dark&x=1", "d2t-private?exp=1&sig="):
			with self.subTest(path=path):
				response = self.get(f"/u/{self.username}/{path}")
				self.assertEqual(response.status_code, 302)
				self.assertEqual(response.headers["Location"], "/login")
				self.assertIn("no-store", response.headers["Cache-Control"])
				self.assertEqual(self.wanted(response), f"/u/{self.username}/{path}")

	def test_the_remembered_page_opens_for_an_invited_editor(self):
		doc = utils.make_prototype(self.user, "d2t-invited", files=SECRET_FILES)
		self.addCleanup(utils.drop_prototype, doc.name)
		editor = utils.make_user("accessed", "d2taccessed")
		self.addCleanup(utils.drop_user, editor)
		sharing.invite(doc, "d2taccessed")
		frappe.db.commit()

		back = self.wanted(self.get(f"/u/{self.username}/d2t-invited"))
		response = utils.request("GET", back, headers=utils.api_auth_header(editor))
		self.assertEqual(response.status_code, 200, response.text[:400])
		self.assertEqual(utils.shell_slot(response.text)["role"], "editor")

	def test_a_private_prototype_answers_like_a_missing_one(self):
		"""The answers must be identical, whichever request asks, or one says the Prototype exists."""
		for params, status in (("", 302), ("?frame=1", 404), ("?exp=1&sig=deadbeef", 404)):
			for path in (
				f"{self.username}/d2t-private",
				f"{self.username}/d2t-no-such-slug",
				"d2tnosuchuser/x",
			):
				with self.subTest(path=path, params=params):
					response = self.get(f"/u/{path}{params}")
					self.assertEqual(response.status_code, status)
					self.assertEqual(response.headers.get("Location"), "/login" if status == 302 else None)
					self.assertNotIn(SECRET_TITLE, response.text)
					self.assertNotIn(SECRET_MARK, response.text)

	def test_signed_in_without_an_invitation_is_still_404(self):
		reader = utils.make_user("accessrd", "d2taccessrd")
		self.addCleanup(utils.drop_user, reader)
		headers = utils.api_auth_header(reader)
		for slug in ("d2t-private", "d2t-no-such-slug"):
			with self.subTest(slug=slug):
				response = utils.request("GET", f"/u/{self.username}/{slug}", headers=headers)
				self.assertEqual(response.status_code, 404)

	def test_a_page_inside_a_frame_is_never_sent_to_login(self):
		"""A Prototype's own code that navigates its frame sends no cookie in Chromium, whoever is signed in."""
		response = utils.request(
			"GET", f"/u/{self.username}/d2t-private?x=1", headers={"Sec-Fetch-Dest": "iframe"}
		)
		self.assertEqual(response.status_code, 404)

	def test_a_public_prototype_serves_a_stranger(self):
		"""The control. Without it, a broken renderer would pass every 404 test."""
		response = self.get(f"/u/{self.username}/d2t-public")
		self.assertEqual(response.status_code, 200)
		self.assertEqual(utils.shell_slot(response.text)["name"], self.public.name)
		frame = self.get(f"/u/{self.username}/d2t-public?frame=1")
		self.assertEqual(frame.status_code, 200)
		self.assertEqual(utils.data_slot(frame.text)["name"], self.public.name)

	# --------------------------------------------------------- the signature

	def test_a_valid_signature_serves_a_private_prototype(self):
		stamp = signature.mint(self.private.name, ttl_seconds=600)
		response = self.get(
			f"/u/{self.username}/d2t-private?exp={stamp['exp']}&sig={stamp['sig']}"
		)
		self.assertEqual(response.status_code, 200, response.text[:400])
		payload = utils.data_slot(response.text)
		self.assertEqual(payload["name"], self.private.name)
		self.assertEqual(payload["chrome"], "off", "a signature opens check's document, never the shell")
		self.assertEqual(utils.credential_keys(payload), [], "nor anything that acts as someone")

	def test_an_expired_signature_falls_through_to_404(self):
		stamp = signature.mint(self.private.name, ttl_seconds=-60)
		response = self.get(
			f"/u/{self.username}/d2t-private?exp={stamp['exp']}&sig={stamp['sig']}"
		)
		self.assertEqual(response.status_code, 404)

	def test_a_wrong_signature_falls_through_to_404(self):
		stamp = signature.mint(self.private.name, ttl_seconds=600)
		wrong = ("0" if stamp["sig"][0] != "0" else "1") + stamp["sig"][1:]
		for exp, sig in (
			(stamp["exp"], wrong),
			(stamp["exp"], "deadbeef"),
			(stamp["exp"] + 1, stamp["sig"]),
			("not-a-number", stamp["sig"]),
			(stamp["exp"], stamp["sig"].upper()),
		):
			with self.subTest(exp=exp, sig=sig):
				response = self.get(f"/u/{self.username}/d2t-private?exp={exp}&sig={sig}")
				self.assertEqual(response.status_code, 404)

	def test_another_prototypes_signature_does_not_open_this_one(self):
		"""The signature covers the hash id, so it opens one Prototype only."""
		stamp = signature.mint(self.public.name, ttl_seconds=600)
		response = self.get(
			f"/u/{self.username}/d2t-private?exp={stamp['exp']}&sig={stamp['sig']}"
		)
		self.assertEqual(response.status_code, 404)

	def test_a_stale_signature_still_serves_a_public_prototype(self):
		"""A bad signature falls through. It never turns a 200 into a 404."""
		stamp = signature.mint(self.public.name, ttl_seconds=-3600)
		response = self.get(f"/u/{self.username}/d2t-public?exp={stamp['exp']}&sig={stamp['sig']}")
		self.assertEqual(response.status_code, 200, response.text[:400])
		self.assertEqual(utils.data_slot(response.text)["name"], self.public.name)

	# ----------------------------------------------------- verify() itself

	def test_verify_never_raises(self):
		for exp, sig in (
			(None, None),
			("", ""),
			("abc", "abc"),
			(1.5, 1.5),
			([], {}),
			(2**63, "x"),
		):
			with self.subTest(exp=exp, sig=sig):
				self.assertFalse(signature.verify(self.private.name, exp, sig))

	def test_verify_accepts_only_its_own_prototype(self):
		stamp = signature.mint(self.private.name, ttl_seconds=600)
		self.assertTrue(signature.verify(self.private.name, stamp["exp"], stamp["sig"]))
		self.assertFalse(signature.verify(self.public.name, stamp["exp"], stamp["sig"]))


class TestViewerWebsiteCache(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		cls.user = utils.make_user("viewercache", "d2tviewercache")
		cls.addClassCleanup(utils.drop_user, cls.user)
		cls.doc = utils.make_prototype(cls.user, "d2t-cache", files=SECRET_FILES)
		cls.addClassCleanup(utils.drop_prototype, cls.doc.name)
		cls.path = f"/u/{utils.username_of(cls.user)}/{cls.doc.slug}"

	def setUp(self):
		# Developer mode normally hides this bug by disabling website caching.
		self.enterContext(patch.dict(frappe.conf, developer_mode=0, disable_website_cache=0))
		self.enterContext(patch.dict(frappe.flags, force_website_cache=False))
		self.enterContext(patch.object(frappe.local, "request", None, create=True))
		self.enterContext(patch.object(frappe.local, "no_cache", False, create=True))
		self.enterContext(patch.object(frappe.local, "form_dict", frappe._dict()))
		self.enterContext(patch.object(frappe.local, "response_headers", frappe._dict()))
		self.enterContext(patch.dict(frappe.local.response, from_cache=False))

	def request(self, path: str, user: str = "Guest"):
		frappe.local.no_cache = False
		frappe.local.response.from_cache = False
		frappe.local.response_headers = frappe._dict()
		set_request(method="GET", path=path)
		url = frappe.local.request.url
		self.addCleanup(frappe.cache.hdel, "website_404", url)
		with set_user(user):
			return get_response(path)

	def test_a_visit_signed_out_does_not_block_the_owner(self):
		guest = self.request(self.path)
		owner = self.request(self.path, self.user)

		self.assertEqual((guest.status_code, guest.headers["Location"]), (302, "/login"))
		self.assertEqual(guest.headers["Cache-Control"], "no-store")
		self.assertEqual(owner.status_code, 200, owner.get_data(as_text=True)[:400])
		self.assertEqual(utils.shell_slot(owner.get_data(as_text=True))["role"], "owner")
		self.assertFalse(frappe.cache.hget("website_404", frappe.local.request.url))

	def test_a_refusal_before_the_invitation_does_not_block_the_editor_after_it(self):
		editor = utils.make_user("viewercached", "d2tviewercached")
		self.addCleanup(utils.drop_user, editor)
		self.assertEqual(self.request(self.path, editor).status_code, 404)

		sharing.invite(self.doc, "d2tviewercached")
		self.assertEqual(self.request(self.path, editor).status_code, 200)

	def test_missing_viewer_paths_are_not_cached(self):
		for path in (f"{self.path}-missing", "/u/d2tmissing/nothing", "/u/d2tmissing"):
			with self.subTest(path=path):
				response = self.request(path, self.user)
				self.assertEqual(response.status_code, 404)
				self.assertFalse(frappe.cache.hget("website_404", frappe.local.request.url))
