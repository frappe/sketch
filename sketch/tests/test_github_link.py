# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Whose browser GitHub's callback counts in, and the code that comes first when GitHub names a work address.

Whole requests through Frappe's own web app, each browser with cookies of its own. Only GitHub's answers and the
mail server are stood in for.
"""

from threading import Thread
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.oauth import create_oauth_state

from sketch import github_link, github_sign_in, organisation, sign_in
from sketch.tests import utils
from sketch.tests.test_github_sign_in import GITHUB

START = "/api/method/sketch.api.continue_sign_in?provider=github"
INVITED_TO = "sketch_after_login"
WORDS = "Your login attempt is invalid or has expired. Please try again."


class Browser:
	"""Somebody's browser: it keeps its cookies from one request to the next."""

	def __init__(self):
		self.client = frappe.utils.get_test_client()
		self.site = frappe.local.site

	def request(self, method: str, path: str, **kwargs):
		"""In a thread, as a web worker is, so nothing of the request reaches the test's own session."""
		answers = []

		def run():
			with patch("frappe.app.get_site_name", return_value=self.site):
				response = self.client.open(path, method=method, **kwargs)
				response.get_data()
				response.close()
				answers.append(response)

		worker = Thread(target=run)
		worker.start()
		worker.join()
		frappe.db.commit()
		return answers[0]

	def leave_for_github(self) -> str:
		"""Press "Continue with GitHub". Returns the `state` GitHub is given."""
		location = self.request("GET", START).headers["Location"]
		return parse_qs(urlparse(location).query)["state"][0]

	def come_back(self, state: str, path: str = GITHUB[0]):
		return self.request("GET", f"{path}code=code&state={state}")

	def enter_code(self, email: str, code: str, github: bool = True):
		body = {"email": email, "code": code, "github": github}
		return self.request("POST", "/api/method/sketch.sign_in.verify_code", json=body)

	def cookie(self, name: str) -> str:
		found = self.client.get_cookie(name)
		return unquote(found.value) if found else ""


class TestGithubLink(IntegrationTestCase):
	def setUp(self):
		self.sent = {}
		self.person = {"id": frappe.generate_hash(length=12), "login": "octo-secret", "name": "Octo Cat"}
		self.primary = ""
		self.addCleanup(frappe.set_user, "Administrator")
		self.stand_in_for_github()
		self.stand_in(sign_in, "_send_email", lambda email, code, words: self.sent.update({email: code}))
		self.email = self.new_address("owner")
		self.owner = self.account(self.email)

	def stand_in(self, where, name: str, answer) -> None:
		put = patch.object(where, name, side_effect=answer)
		put.start()
		self.addCleanup(put.stop)

	def stand_in_for_github(self) -> None:
		def answer(url, **_kwargs):
			emails = [{"email": self.primary, "primary": True, "verified": True}]
			return MagicMock(json=lambda: emails if url == "/user/emails" else dict(self.person))

		session = MagicMock()
		session.get.side_effect = answer
		flow = MagicMock()
		flow.get_auth_session.return_value = session
		flow.get_session.return_value = session
		flow.get_authorize_url.side_effect = lambda **data: f"https://github.example/a?{urlencode(data)}"
		endpoints = {"github": {"api_endpoint": "me", "redirect_uri": GITHUB[0]}}
		for name, value in {
			"frappe.utils.oauth.get_oauth2_flow": flow,
			"frappe.utils.oauth.get_oauth2_providers": endpoints,
			"sketch.api._social_logins": ["github"],
			"frappe.integrations.doctype.social_login_key.social_login_key.provider_allows_signup": True,
		}.items():
			put = patch(name, return_value=value)
			put.start()
			self.addCleanup(put.stop)

	def new_address(self, label: str, domain: str = "example.com") -> str:
		email = f"{utils.PREFIX}-link-{label}-{frappe.generate_hash(length=6)}@{domain}"
		self.addCleanup(self.drop, email)
		return email

	def drop(self, email: str) -> None:
		frappe.set_user("Administrator")
		utils.drop_user(email)
		frappe.cache.delete_value([sign_in._key(kind, email) for kind in ("code", "tries")])

	def account(self, email: str, github_id: str = "") -> str:
		"""Made by an email code. `github_id`: as every account on the live site has."""
		name = sign_in._make_user(email)
		if github_id:
			doc = frappe.get_doc("User", name)
			doc.set_social_login_userid("github", userid=github_id, username="octo")
			doc.save(ignore_permissions=True)
		frappe.db.commit()
		return name

	def ids(self, user: str) -> list[str]:
		return frappe.get_all("User Social Login", {"parent": user, "provider": "github"}, pluck="userid")

	def sessions(self, user: str) -> int:
		return frappe.db.count("Sessions", {"user": user})

	def github(self, browser: Browser, email: str = ""):
		"""The whole trip to GitHub, whose primary address is `email`."""
		self.primary = email or self.email
		return browser.come_back(browser.leave_for_github())

	def new_code(self, email: str = "") -> str:
		"""As the page asks for one."""
		email = email or self.email
		response = Browser().request("POST", "/api/method/sketch.sign_in.send_code", json={"email": email})
		self.assertEqual(response.status_code, 200, response.text[:400])
		return self.sent[email]

	def assert_signed_in(self, response, browser: Browser, user: str) -> None:
		self.assertLess(response.status_code, 400, response.text[:400])
		self.assertEqual(browser.cookie("user_id"), user)

	def assert_asks_for_code(self, response, browser: Browser) -> None:
		self.assertEqual((response.status_code, response.headers.get("Location")), (302, "/login"))
		self.assertIn(browser.cookie("user_id"), ("", "Guest"))
		self.assertEqual(self.sessions(self.owner), 0)
		self.assertEqual(self.ids(self.owner), [])

	# ------------------------------------------- what GitHub may not open

	def test_a_work_address_github_still_lists_does_not_open_its_owners_account(self):
		"""By none of the URLs that reach the callback."""
		self.primary = self.email
		for path in GITHUB:
			with self.subTest(path=path):
				browser = Browser()
				self.assert_asks_for_code(browser.come_back(browser.leave_for_github(), path), browser)
		self.assertEqual(self.sent, {}, "the page asks for the code, with the limits it has")

	def test_the_code_step_opens_and_the_waiting_id_is_nowhere_to_read(self):
		browser = Browser()
		back = self.github(browser)
		page = browser.request("GET", "/login")
		self.assertIn(f'var codeAddress = "{self.email}";', page.text)
		seen = page.text + str(back.headers) + str(page.headers) + browser.cookie(github_link.COOKIE)
		for secret in (self.person["id"], self.person["login"]):
			self.assertNotIn(secret, seen)
		held = [line for line in back.headers.getlist("Set-Cookie") if line.startswith(github_link.COOKIE)]
		self.assertIn("HttpOnly", held[0])

	# ------------------------------------------- whose browser it is

	def live(self, label: str = "live") -> str:
		"""An account GitHub opens with no extra step: every one on the live site."""
		self.primary = self.new_address(label, "gmail.com")
		return self.account(self.primary, self.person["id"])

	def assert_refused(self, response, browser: Browser, user: str = "") -> None:
		"""On /login, which says so. `user` is who was signed in there already, and still is."""
		found = (response.status_code, response.headers.get("Location"))
		self.assertEqual(found, (302, github_sign_in.REFUSED_PATH), response.text[:400])
		self.assertIn(browser.cookie("user_id"), (user,) if user else ("", "Guest"))
		page = browser.request("GET", github_sign_in.REFUSED_PATH)
		if user:
			self.assertEqual(page.status_code, 301, "they are signed in, so /login sends them on")
			self.assertIn("no-store", page.headers["Cache-Control"], "this once")
		else:
			self.assertIn(f'role="alert">{WORDS}</p>', page.text)

	def test_a_callback_from_another_browser_signs_nobody_in(self):
		"""An attacker's own `code` and `state`, by every URL, opened by somebody signed out or signed in."""
		attacker = self.live("attacker")
		for path in GITHUB:
			with self.subTest(path=path):
				victim = Browser()
				self.assert_refused(victim.come_back(Browser().leave_for_github(), path), victim)
		pressed_too = Browser()
		pressed_too.leave_for_github()
		self.assert_refused(pressed_too.come_back(Browser().leave_for_github()), pressed_too)
		self.assertEqual(self.sessions(attacker), 0)

		victim = Browser()
		self.assert_signed_in(
			victim.enter_code(self.email, self.new_code(), github=False), victim, self.owner
		)
		self.assert_refused(victim.come_back(Browser().leave_for_github()), victim, self.owner)
		self.assertEqual(self.sessions(attacker), 0)

	def test_a_state_no_button_made_signs_nobody_in(self):
		"""Forged, or one that core made for its own login page, or from before this was released."""
		self.live()
		for state in ("forged", "", create_oauth_state("/")):
			with self.subTest(state=state):
				browser = Browser()
				browser.leave_for_github()
				self.assert_refused(browser.come_back(state), browser)

	def test_cancel_at_github_comes_back_to_login(self):
		"""GitHub sends an error in place of a `code`. The next press works, by every URL."""
		user = self.live()
		for path in GITHUB:
			with self.subTest(path=path):
				browser = Browser()
				state = browser.leave_for_github()
				said = f"error=access_denied&error_description=The+user+has+denied+access&state={state}"
				self.assert_refused(browser.request("GET", path + said), browser)
				self.assert_refused(browser.come_back(state, path), browser)
				self.assert_signed_in(browser.come_back(browser.leave_for_github(), path), browser, user)
		self.assert_refused(Browser().request("GET", GITHUB[0]), Browser())

	def test_a_provider_the_database_reads_as_github_is_github(self):
		"""It takes these for "github", and core then looks for a provider of that very spelling."""
		self.live()
		for spelled in ("github%20", "g%C3%ADthub", "gi%CC%81thub", "github%00", "GITHUB/"):
			with self.subTest(spelled=spelled):
				path = f"/api/method/frappe.integrations.oauth2_logins.custom/{spelled}?"
				self.assert_refused(Browser().come_back("forged", path), Browser())

	def test_github_is_asked_nothing_about_a_refused_one(self):
		with patch("frappe.utils.oauth.get_info_via_oauth") as asked:
			self.assert_refused(Browser().come_back("forged"), Browser())
		asked.assert_not_called()

	def test_two_tabs_and_a_press_after_back_all_come_home(self):
		user = self.live()
		for order in ((0, 1), (1, 0)):
			with self.subTest(order=order):
				browser = Browser()
				browser.request("GET", "/login")
				states = [browser.leave_for_github(), browser.leave_for_github()]
				for tab in order:
					self.assert_signed_in(browser.come_back(states[tab]), browser, user)

	def test_a_tab_at_github_survives_the_code_step_of_another(self):
		user, live = self.live(), self.primary
		browser = Browser()
		waiting = browser.leave_for_github()
		self.person["id"] = frappe.generate_hash(length=12)
		self.assertEqual(self.github(browser, self.email).headers.get("Location"), "/login")
		browser.request("GET", "/login")
		self.primary = live
		self.assert_signed_in(browser.come_back(waiting), browser, user)

	def test_the_same_callback_again_leaves_them_signed_in(self):
		"""Reload, or Back to it."""
		user = self.live()
		browser = Browser()
		state = browser.leave_for_github()
		self.assert_signed_in(browser.come_back(state), browser, user)
		self.assert_refused(browser.come_back(state), browser, user)

	def test_after_too_long_at_github_the_next_press_works(self):
		"""The cookie and the record have both run out."""
		user = self.live()
		browser = Browser()
		state = browser.leave_for_github()
		browser.client.delete_cookie(github_link.BROWSER_COOKIE)
		frappe.cache.delete_value(github_link._key("start", state))
		self.assert_refused(browser.come_back(state), browser)
		self.assert_signed_in(browser.come_back(browser.leave_for_github()), browser, user)

	def test_the_cookie_can_come_back_from_github(self):
		"""Lax rides a top-level GET from another site. No script reads it, and each press renews it."""
		browser = Browser()
		for press in ("first", "second"):
			with self.subTest(press=press):
				headers = browser.request("GET", START).headers.getlist("Set-Cookie")
				(cookie,) = [one for one in headers if one.startswith(github_link.BROWSER_COOKIE)]
				for part in ("HttpOnly", "SameSite=Lax", f"Max-Age={github_link.SECONDS}", "Path=/"):
					self.assertIn(part, cookie)

	def test_login_shows_no_words_to_anybody_else(self):
		for path in ("/login", "/login?github=<b>x</b>"):
			self.assertNotIn(WORDS, Browser().request("GET", path).text)

	# ------------------------------------------- the code, and the link

	def test_the_right_code_signs_in_and_links_so_the_next_time_needs_none(self):
		browser = Browser()
		self.github(browser)
		browser.request("GET", "/login")
		code = self.new_code()
		wrong = "000000" if code != "000000" else "111111"
		self.assertEqual(browser.enter_code(self.email, wrong).status_code, 417)
		self.assertEqual(self.ids(self.owner), [])

		self.assert_signed_in(browser.enter_code(self.email, code), browser, self.owner)
		self.assertEqual(self.ids(self.owner), [self.person["id"]])

		again = Browser()
		self.assert_signed_in(self.github(again), again, self.owner)

	def test_it_links_once(self):
		browser = Browser()
		self.github(browser)
		self.assertEqual(browser.enter_code(self.email, self.new_code()).status_code, 200)
		frappe.db.delete("User Social Login", {"parent": self.owner, "provider": "github"})
		frappe.cache.delete_keys("sketch-sign-in|wait")
		self.assertEqual(browser.enter_code(self.email, self.new_code()).status_code, 200)
		self.assertEqual(self.ids(self.owner), [])

	def test_an_attackers_link_never_connects_their_github(self):
		"""Their own `code` and `state`, opened in the owner's browser. The owner enters the code; it signs them in."""
		attacker = Browser()
		self.primary = self.email
		for pressed_too in (False, True):
			with self.subTest(owner_pressed_the_button_too=pressed_too):
				owner = Browser()
				if pressed_too:
					owner.leave_for_github()
				self.assert_refused(owner.come_back(attacker.leave_for_github()), owner)
				self.assertIn('var codeAddress = "";', owner.request("GET", "/login").text)
				frappe.cache.delete_keys("sketch-sign-in|wait")
				code = self.new_code()
				self.assert_signed_in(owner.enter_code(self.email, code), owner, self.owner)
				self.assertEqual(self.ids(self.owner), [])

	def test_a_code_entered_in_another_browser_links_nothing(self):
		"""The leaver's browser waits. The owner, asked for a code or not, signs in on their own."""
		leaver, owner = Browser(), Browser()
		self.github(leaver)
		self.assert_signed_in(owner.enter_code(self.email, self.new_code()), owner, self.owner)
		self.assertEqual(self.ids(self.owner), [])

	def test_it_waits_for_that_address_alone(self):
		other = self.new_address("other")
		self.account(other)
		browser = Browser()
		self.github(browser)
		self.assert_signed_in(browser.enter_code(other, self.new_code(other)), browser, other)
		self.assertEqual((self.ids(other), self.ids(self.owner)), ([], []))

	def test_whoever_comes_to_the_computer_next_starts_without_it(self):
		"""They open /login again, or type the address where the first person left the page."""
		for opens_login_again in (True, False):
			with self.subTest(opens_login_again=opens_login_again):
				browser = Browser()
				self.github(browser)
				self.assertIn(self.email, browser.request("GET", "/login").text)
				if opens_login_again:
					self.assertIn('var codeAddress = "";', browser.request("GET", "/login").text)
				frappe.cache.delete_keys("sketch-sign-in|wait")
				browser.enter_code(self.email, self.new_code(), github=opens_login_again)
				self.assertGreater(self.sessions(self.owner), 0)
				self.assertEqual(self.ids(self.owner), [])

	def test_an_id_the_account_has_is_never_replaced(self):
		email = self.new_address("linked")
		self.account(email, "another-id")
		browser = Browser()
		self.assertEqual(self.github(browser, email).headers.get("Location"), "/login")
		self.assert_signed_in(browser.enter_code(email, self.new_code(email)), browser, email)
		self.assertEqual(self.ids(email), ["another-id"])

	def test_an_id_two_other_accounts_hold_goes_to_no_third(self):
		for label in ("one", "two"):
			self.account(self.new_address(label), self.person["id"])
		browser = Browser()
		self.assert_asks_for_code(self.github(browser), browser)
		self.assert_signed_in(browser.enter_code(self.email, self.new_code()), browser, self.owner)
		self.assertEqual(self.ids(self.owner), [])

	def test_a_disabled_account_stays_closed(self):
		frappe.db.set_value("User", self.owner, "enabled", 0)
		frappe.db.commit()
		browser = Browser()
		self.assert_asks_for_code(self.github(browser), browser)
		self.assertEqual(browser.enter_code(self.email, self.new_code()).status_code, 403)
		self.assertEqual((self.sessions(self.owner), self.ids(self.owner)), (0, []))

	def test_the_page_they_were_going_to_survives(self):
		"""An invite, a join link and a shared page all wait in one cookie, which `/` reads after signing in."""
		for path in ("/join/acme.example", "/u/somebody/deals?key=secret", "/settings"):
			with self.subTest(path=path):
				browser = Browser()
				browser.client.set_cookie(INVITED_TO, quote(path, safe=""))
				self.github(browser)
				browser.request("GET", "/login")
				frappe.cache.delete_keys("sketch-sign-in|wait")
				frappe.db.delete("User Social Login", {"parent": self.owner, "provider": "github"})
				done = browser.enter_code(self.email, self.new_code())
				self.assertIn(done.json["message"]["redirect"], ("/", "/welcome"))
				self.assertEqual(browser.cookie(INVITED_TO), path)

	# ------------------------------------------- what stays as it was

	def test_every_account_that_has_its_github_id_signs_in_with_no_extra_step(self):
		"""All of those on the live site. A work or a personal address, and one GitHub has a new address for."""
		for domain, moved in (("example.com", False), ("gmail.com", False), ("example.com", True)):
			with self.subTest(domain=domain, moved=moved):
				self.person["id"] = frappe.generate_hash(length=12)
				email = self.new_address("live", domain)
				self.account(email, self.person["id"])
				browser = Browser()
				response = self.github(browser, self.new_address("moved") if moved else email)
				self.assert_signed_in(response, browser, email)
				self.assertNotIn("/login", response.headers["Location"])
				self.assertEqual(self.ids(email), [self.person["id"]])
		self.assertEqual(self.sent, {})

	def test_a_personal_address_still_opens_its_account(self):
		email = self.new_address("personal", "gmail.com")
		self.account(email)
		browser = Browser()
		self.assert_signed_in(self.github(browser, email), browser, email)
		self.assertEqual(self.ids(email), [self.person["id"]])

	def test_somebody_new_with_a_work_address_signs_up_without_a_code(self):
		email = self.new_address("new")
		browser = Browser()
		self.assert_signed_in(self.github(browser, email), browser, email)
		self.assertEqual(self.ids(email), [self.person["id"]])
		self.assertEqual(organisation.unproved(email), [email])
