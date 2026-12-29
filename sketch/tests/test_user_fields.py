# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The fields on a person's own User row that only Sketch may write (`sketch.install.lock_user_fields`).

Everyone can save their own User row over REST, so each door is tried as the browser or an agent would.
"""

import itertools
import json

import frappe
from frappe.tests import IntegrationTestCase

from sketch import github_sign_in, profile, visits, welcome
from sketch.tests import utils


class TestLockedUserFields(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_webserver()

	def setUp(self):
		super().setUp()
		self.username = f"d2t-lock-{frappe.generate_hash(length=6)}"
		self.user = utils.make_user(f"lock-{frappe.generate_hash(length=6)}", self.username)
		self.addCleanup(utils.drop_user, self.user)
		self.headers = utils.api_auth_header(self.user)

	def send(self, verb: str, path: str, data: dict) -> int:
		answer = utils.request(verb, path, headers=self.headers, json=data)
		# This connection still reads the snapshot from before the request.
		frappe.db.rollback()
		return answer.status_code

	def doors(self, **values):
		"""Every way to save values on one's own User row, one at a time: two of them send the row as it is then."""
		method = "/api/method/frappe."
		yield "PUT", f"/api/resource/User/{self.user}", values
		yield "PATCH", f"/api/v2/document/User/{self.user}", values
		yield (
			"POST",
			f"{method}client.set_value",
			{"doctype": "User", "name": self.user, "fieldname": values},
		)
		yield "POST", f"{method}client.save", {"doc": {**self.row(), **values}}
		yield (
			"POST",
			f"{method}desk.form.save.savedocs",
			{"doc": json.dumps({**self.row(), **values}), "action": "Save"},
		)

	def profile_form(self, **values):
		"""Core's own page for this, /update-profile. It ignores field permissions."""
		form = {"web_form": "edit-profile", "data": json.dumps({**self.row(), **values})}
		yield "POST", "/api/method/frappe.website.doctype.web_form.web_form.accept", form

	def row(self) -> dict:
		return json.loads(frappe.get_doc("User", self.user).as_json())

	def test_a_person_can_still_save_their_own_name(self):
		"""The doors do open, so the tests below are not passing on a refused request."""
		for door in self.doors(last_name="Newname"):
			with self.subTest(path=door[1]):
				self.assertEqual(self.send(*door), 200)
				self.assertEqual(frappe.db.get_value("User", self.user, "last_name"), "Newname")
				frappe.db.set_value("User", self.user, "last_name", "", update_modified=False)
				frappe.db.commit()

	def test_nobody_writes_their_own_social_logins(self):
		github_id = str(int(frappe.generate_hash(length=10), 16))
		row = {"doctype": "User Social Login", "provider": "github", "userid": github_id}
		child = {**row, "parent": self.user, "parenttype": "User", "parentfield": "social_logins"}
		doors = [
			*self.doors(social_logins=[row]),
			("POST", "/api/resource/User Social Login", child),
			("POST", "/api/method/frappe.client.insert", {"doc": child}),
		]
		for door in doors:
			with self.subTest(path=door[1]):
				self.send(*door)
				self.assertIsNone(github_sign_in.account_with_github_id(github_id))
				self.assertFalse(frappe.db.exists("User Social Login", {"userid": github_id}))

	def test_nobody_changes_the_social_login_they_have(self):
		doc = frappe.get_doc("User", self.user)
		doc.set_social_login_userid("github", userid="1", username="mine")
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		name = next(row.name for row in doc.social_logins if row.provider == "github")
		for door in (
			("PUT", f"/api/resource/User Social Login/{name}", {"userid": "2"}),
			(
				"POST",
				"/api/method/frappe.client.set_value",
				{"doctype": "User Social Login", "name": name, "fieldname": "userid", "value": "2"},
			),
			("DELETE", f"/api/resource/User Social Login/{name}", {}),
			*self.doors(social_logins=[]),
		):
			with self.subTest(path=door[1]):
				self.send(*door)
				self.assertEqual(frappe.db.get_value("User Social Login", name, "userid"), "1")

	def test_the_username_stays_fixed(self):
		"""Only Sketch says that the username step is still ahead."""
		for door in self.doors(**{welcome.FIELD: 1}):
			with self.subTest(path=door[1]):
				self.send(*door)
				self.assertFalse(welcome.pending(self.user))
				self.send("PUT", f"/api/resource/User/{self.user}", {"username": "d2t-lock-other"})
				self.assertEqual(utils.username_of(self.user), self.username)

	def test_nobody_points_their_photo_at_another_site(self):
		"""Everyone who opens the feed would load it. The rest of what they save is saved."""
		mine = "https://avatars.githubusercontent.com/u/1?v=4"
		for photo in (mine, ""):
			frappe.db.set_value("User", self.user, "user_image", photo, update_modified=False)
			frappe.db.commit()
			values = {"user_image": "https://photos.example/me.png", "last_name": "Newname"}
			for door in itertools.chain(self.doors(**values), self.profile_form(**values)):
				with self.subTest(photo=photo, path=door[1]):
					self.assertEqual(self.send(*door), 200)
					saved = frappe.db.get_value("User", self.user, ["user_image", "last_name"])
					self.assertEqual((saved[0] or "", saved[1]), (photo, "Newname"))
					frappe.db.set_value("User", self.user, "last_name", "", update_modified=False)
					frappe.db.commit()

	def test_a_photo_here_or_at_github_is_saved(self):
		for photo in ("/files/me.png", "https://avatars.githubusercontent.com/u/2?v=4"):
			for door in self.doors(user_image=photo):
				with self.subTest(photo=photo, path=door[1]):
					self.assertEqual(self.send(*door), 200)
					self.assertEqual(frappe.db.get_value("User", self.user, "user_image"), photo)
					frappe.db.set_value("User", self.user, "user_image", "", update_modified=False)
					frappe.db.commit()

	def test_a_desk_user_keeps_the_photo_an_admin_gives_them(self):
		"""The rule is for people who sign up to Sketch, not for the site's own staff."""
		staff = frappe.get_doc(
			{"doctype": "User", "email": f"d2t-staff-{self.username}@example.com", "first_name": "Staff"}
		)
		staff.append("roles", {"role": "System Manager"})
		staff.user_image = "https://photos.example/staff.png"
		staff.insert(ignore_permissions=True)
		self.addCleanup(utils.drop_user, staff.name)
		self.assertEqual(frappe.db.get_value("User", staff.name, "user_image"), staff.user_image)

	def test_nobody_writes_the_other_fields_sketch_adds(self):
		for field, value in (
			(profile.PHOTO_SOURCE_FIELD, profile.UPLOAD),
			(visits.SOURCE_FIELD, "elsewhere"),
		):
			before = frappe.db.get_value("User", self.user, field)
			for door in self.doors(**{field: value}):
				with self.subTest(field=field, path=door[1]):
					self.send(*door)
					self.assertEqual(frappe.db.get_value("User", self.user, field), before)

	def test_every_field_sketch_adds_to_user_is_locked(self):
		"""A field added later has to be locked too, or this names it."""
		meta = frappe.get_meta("User")
		added = [df.fieldname for df in meta.fields if df.fieldname.startswith("sketch_")]
		self.assertGreaterEqual(len(added), 3)
		for field in ("social_logins", *added):
			with self.subTest(field=field):
				self.assertEqual(meta.get_field(field).permlevel, 1)
