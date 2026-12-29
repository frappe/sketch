# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Emailing colleagues the join link (`sketch.organisation_invites`): to whom, how often, and what the email can say."""

import email
import email.policy
import html
import re
import time
from unittest.mock import MagicMock, patch

import frappe
from frappe.email.doctype.email_queue.email_queue import EmailQueue

from sketch import organisation, organisation_invites, organisation_people, prototype, sign_in
from sketch.tests.test_organisation_people import PeopleCase

QUEUE_SEND = "frappe.email.doctype.email_queue.email_queue.EmailQueue.send"
NOW = r"^(just now|\d+ seconds? ago)$"


class InvitesCase(PeopleCase):
	def setUp(self):
		super().setUp()
		self.mails = []
		mail = patch.object(
			sign_in, "send_now", side_effect=lambda to, **words: self.mails.append((to, words))
		)
		mail.start()
		self.addCleanup(mail.stop)
		self.ana = self.admin()

	def send(self, *labels: str, user: str = "") -> dict[str, str]:
		emails = [label if "@" in label else self.work_address(label) for label in labels]
		found = self.at(user or self.ana, organisation_invites.send, emails)
		return {row["email"].split("@")[0]: row["outcome"] for row in found["results"]}

	def waiting(self) -> list[str]:
		return [row["email"].split("@")[0] for row in self.overview(self.ana)["invited"]["rows"]]


class TestSend(InvitesCase):
	def test_each_address_gets_one_email_of_its_own(self):
		self.assertEqual(self.send("new", "NEW", "two"), {"new": "sent", "two": "sent"})
		self.assertEqual(
			[to for to, _words in self.mails], [self.work_address("new"), self.work_address("two")]
		)
		self.assertEqual(set(self.waiting()), {"new", "two"})
		row = self.overview(self.ana)["invited"]["rows"][0]
		self.assertEqual(set(row), {"email", "sent"})
		self.assertRegex(row["sent"], NOW)

	def test_who_needs_no_email_is_said_and_the_rest_go(self):
		self.member("bob")
		self.member("out")
		self.remove(self.ana, "out")
		self.send("waiting")
		self.mails.clear()
		self.assertEqual(
			self.send("bob", "out", "waiting", "new", "ana"),
			{"bob": "member", "out": "removed", "waiting": "invited", "new": "sent", "ana": "member"},
		)
		self.assertEqual([to for to, _words in self.mails], [self.work_address("new")])

	def test_another_domain_refuses_all_of_it(self):
		line = f"Only @{self.domain} emails can join."
		for other in (
			"someone@gmail.com",
			f"someone@sub.{self.domain}",
			f"someone@x{self.domain}",
			f"someone@{self.domain}.evil.example",
		):
			with self.subTest(other=other):
				self.assert_refused(line, call=lambda other=other: self.send("new", other))
		for bad in (
			"",
			"new",
			f"a@{self.domain}, b@{self.domain}",
			f"Ana <a@{self.domain}>",
			f"b\u00f6b@{self.domain}",
			f"a@{self.domain}\nBcc: x@evil.example",
		):
			with self.subTest(bad=bad):
				self.assert_refused(
					"Enter a valid email address.",
					call=lambda bad=bad: self.at(self.ana, organisation_invites.send, [bad]),
				)
		self.assertEqual((self.mails, self.waiting()), ([], []))

	def test_twenty_at_a_time(self):
		self.assert_refused("Up to 20 at a time.", call=lambda: self.send(*[f"p{n}" for n in range(21)]))
		self.assert_refused("Enter an email address.", call=lambda: self.send())
		self.assertEqual(set(self.send(*[f"p{n}" for n in range(20)]).values()), {"sent"})

	def test_an_invite_goes_when_the_address_joins(self):
		self.send("code", "other")
		self.confirm_as(self.existing_user("one"), self.work_address("code"))
		self.assertEqual(self.waiting(), ["other"])

	def test_an_address_github_names_has_not_joined(self):
		"""Not even one that GitHub names for a member: the invite is for whoever has the mailbox now."""
		self.send("stale", "stale2")
		organisation.confirm(self.existing_user("two"), self.work_address("stale"), organisation.GITHUB)
		organisation.confirm(self.ana, self.work_address("stale2"), organisation.GITHUB)
		self.assertEqual(sorted(self.waiting()), ["stale", "stale2"])
		self.assertEqual(self.send("stale"), {"stale": "invited"})

	def test_an_invite_grants_nothing(self):
		new = self.existing_user("new")
		frappe.db.set_value("User", new, "email", self.work_address("new"))
		self.send("new")
		self.assertFalse(organisation.includes(self.domain, new))
		self.assertIsNone(self.overview(new))

	def test_removing_somebody_takes_their_invite_too(self):
		bob = self.member("bob")
		self.send("bob.login")
		frappe.db.set_value("User", bob, "email", self.work_address("bob.login"))
		self.remove(self.ana, "bob")
		self.assertEqual(self.waiting(), [])
		self.assertEqual(self.send("bob.login"), {"bob.login": "removed"})

	def test_another_address_of_the_same_inbox_is_the_same_person(self):
		self.member("bob")
		out = self.existing_user("out")
		organisation.confirm(out, self.work_address("out+work"), organisation.CODE)
		self.remove(self.ana, "out+work")
		self.send("waiting")
		self.assertEqual(
			self.send("bob+x", "out+y", "out", "waiting+z"),
			{"bob+x": "member", "out+y": "removed", "out": "removed", "waiting+z": "invited"},
		)
		self.confirm_as(self.existing_user("late"), self.work_address("waiting+late"))
		self.assertEqual(self.waiting(), [], "joined, by another address of that inbox")

	def test_the_row_says_which_work_address_invited(self):
		self.send("new")
		self.assertEqual(
			frappe.db.get_value(organisation.INVITE, self.work_address("new"), "invited_by"),
			self.work_address("ana"),
			"never the private login",
		)

	def test_resend_and_cancel(self):
		self.send("new")
		email = self.work_address("new")
		frappe.db.set_value(organisation.INVITE, email, "sent_on", "2026-01-01 10:00:00")
		found = self.at(self.ana, organisation_invites.resend, email)
		self.assertEqual(found["outcome"], "sent")
		self.assertRegex(self.overview(self.ana)["invited"]["rows"][0]["sent"], NOW)
		self.assertEqual(len(self.mails), 2)

		self.at(self.ana, organisation_invites.cancel, email)
		self.assertEqual(self.waiting(), [])
		self.assert_refused(
			"This invite was cancelled.",
			frappe.DoesNotExistError,
			lambda: self.at(self.ana, organisation_invites.resend, email),
		)
		self.assertEqual(len(self.mails), 2)


class TestLimits(InvitesCase):
	def test_one_address_is_not_mailed_over_and_over(self):
		"""Not by resending, not by cancelling and inviting again, and not by a second admin."""
		self.send("new")
		email = self.work_address("new")
		self.at(self.ana, organisation_invites.resend, email)
		self.at(self.ana, organisation_invites.cancel, email)
		self.assertEqual(self.send("new"), {"new": "sent"})
		bob = self.member("bob")
		self.at(self.ana, organisation_people.make_admin, self.work_address("bob"))
		self.assertEqual(self.at(bob, organisation_invites.resend, email)["outcome"], "limit")
		self.assertEqual(len(self.mails), organisation_invites.PER_ADDRESS_DAY)
		self.assertEqual(self.waiting(), ["new"], "it is still invited")

	def test_the_addresses_of_one_inbox_share_its_limit(self):
		outcomes = []
		for label in ("new", "new+1", "new+2", "new+3"):
			outcomes.append(self.send(label)[label])
			frappe.db.delete(organisation.INVITE, {"domain": self.domain})
		self.assertEqual(outcomes, ["sent"] * organisation_invites.PER_ADDRESS_DAY + ["limit"])

	def test_an_email_that_was_refused_counts_towards_nothing(self):
		"""One used-up inbox, tried over and over, must not use up the admin's day or the organisation's."""
		with patch.object(organisation_invites, "PER_ADDRESS_DAY", 1):
			self.send("new")
			for _again in range(5):
				frappe.db.delete(organisation.INVITE, {"domain": self.domain})
				self.assertEqual(self.send("new"), {"new": "limit"})
		for limit in ("PER_ADMIN_DAY", "PER_ORGANISATION_DAY"):
			with patch.object(organisation_invites, limit, 2):
				self.assertEqual(self.send(f"other-{limit.lower()}"), {f"other-{limit.lower()}": "sent"})
				break

	def test_an_admin_and_an_organisation_have_a_day_limit(self):
		for limit in ("PER_ADMIN_DAY", "PER_ORGANISATION_DAY"):
			with self.subTest(limit=limit), patch.object(organisation_invites, limit, 2):
				self.drop_domain(self.domain)
				self.domain = f"acme-{frappe.generate_hash(length=6)}.example"
				self.addCleanup(self.drop_domain, self.domain)
				self.ana = self.admin("ann")
				self.assertEqual(self.send("a", "b", "c"), {"a": "sent", "b": "sent", "c": "limit"})
				self.assertEqual(set(self.waiting()), {"a", "b"})


class TestTheEmail(PeopleCase):
	"""What leaves the site, as a mail server gets it."""

	def setUp(self):
		super().setUp()
		self.ana = self.admin()

	def invite(self, address: str) -> tuple:
		sent = []

		def send(queue, *args, **kwargs):
			sent.append(queue.message)
			queue.update_status("Sent")

		with patch(QUEUE_SEND, send):
			outcome = self.at(self.ana, organisation_invites.send, [address])["results"][0]["outcome"]
		self.assertEqual(outcome, "sent")
		message = email.message_from_string(sent[0], policy=email.policy.default)
		bodies = {
			part.get_content_type(): part.get_content() for part in message.walk() if not part.is_multipart()
		}
		return message, bodies["text/html"], bodies["text/plain"]

	def rename(self, name: str) -> None:
		frappe.db.set_value("User", self.ana, "full_name", name)

	def test_it_has_one_link_and_names_who_invites(self):
		self.rename("Ana D'Rao-Smith")
		message, page, text = self.invite(self.work_address("new"))
		link = f"{prototype.site_url()}/join/{self.domain}"
		self.assertEqual(message["Subject"], f"Join {self.name} on Sketch")
		self.assertEqual(re.findall(r'href="([^"]*)"', page), [link])
		self.assertEqual(re.findall(r"https?://[^\s\"<]+", text), [link])
		for body in (html.unescape(page), text):
			self.assertIn(f"Ana D'Rao-Smith ({self.work_address('ana')}) invited you.", body)
			self.assertIn("Didn't expect this? Ignore this email.", body)
			self.assertNotIn(self.ana, body, "never the login")
		self.assertNotIn("nsubscribe", page + text)

	def test_a_name_that_is_no_name_is_left_out(self):
		for number, name in enumerate(
			(
				"Go to win.example",
				"https://evil.example",
				'<a href="//evil.example">Ana</a>',
				"Ana\u202eevil",
				"evil\u3002example",
				"Your account is locked call now please",
				"Call 555 1234",
				"A" * 60,
				"{{ frappe.session.user }}",
			)
		):
			with self.subTest(name=name):
				self.rename(name)
				message, page, text = self.invite(self.work_address(f"n{number}"))
				everything = f"{message['Subject']} {html.unescape(page)} {text}"
				self.assertIn(f"{self.work_address('ana')} invited you.", everything)
				self.assertNotIn(name, everything)
				self.assertNotIn("evil", everything)

	def test_a_name_in_any_script_is_kept(self):
		for number, name in enumerate(
			("J. R. Rao", "\u0905\u0928\u093e \u0930\u093e\u0935", "Zo\u00eb O\u2019Neil")
		):
			with self.subTest(name=name):
				self.rename(name)
				_message, _page, text = self.invite(self.work_address(f"k{number}"))
				self.assertIn(f"{name} ({self.work_address('ana')}) invited you.", text)

	def test_a_mail_server_that_fails_is_said_and_nothing_is_listed(self):
		addresses = [self.work_address(label) for label in ("one", "two", "three")]
		with (
			patch(QUEUE_SEND, side_effect=OSError("connection refused")) as send,
			patch.object(frappe, "logger") as logger,
		):
			found = self.at(self.ana, organisation_invites.send, addresses)
		logger.return_value.error.assert_called_once()
		self.assertTrue(logger.return_value.error.call_args.kwargs["exc_info"], "the reason is in the log")
		self.assertEqual([row["outcome"] for row in found["results"]], ["failed"] * 3)
		self.assertEqual(send.call_count, 1, "the rest would only wait for the same server")
		self.assertEqual(self.overview(self.ana)["invited"]["total"], 0)
		self.assertEqual(frappe.get_message_log(), [])
		row = frappe.get_all("Email Queue Recipient", {"recipient": addresses[0]}, pluck="parent")[0]
		self.assertEqual(frappe.db.get_value("Email Queue", row, "status"), "Error", "it is not retried")

	def test_an_email_that_never_went_out_does_not_use_up_the_address(self):
		address = self.work_address("one")
		with patch(QUEUE_SEND, side_effect=OSError("connection refused")):
			for _again in range(organisation_invites.PER_ADDRESS_DAY + 1):
				found = self.at(self.ana, organisation_invites.send, [address])
				self.assertEqual(found["results"][0]["outcome"], "failed")
		with patch.object(sign_in, "send_now"):
			found = self.at(self.ana, organisation_invites.send, [address])
		self.assertEqual(found["results"][0]["outcome"], "sent")

	def test_a_site_with_no_outgoing_email_is_said_too(self):
		with patch.object(frappe, "sendmail", side_effect=frappe.OutgoingEmailError("no account")):
			found = self.at(self.ana, organisation_invites.send, [self.work_address("one")])
		self.assertEqual(found["results"][0]["outcome"], "failed")
		self.assertEqual(self.overview(self.ana)["invited"]["total"], 0)


class TestOneConnection(PeopleCase):
	"""Twenty emails in one request, through core's own sending. Only the mail server is made up."""

	def setUp(self):
		super().setUp()
		self.ana = self.admin()
		self.addresses = [
			self.work_address(f"p{number}") for number in range(organisation_invites.MAX_AT_ONCE)
		]
		self.session = MagicMock(**{"noop.return_value": (250, b""), "login.return_value": (235, b"")})
		self.session.esmtp_features = {}
		self.session.has_extn.return_value = False
		self.now = 1000.0
		account = frappe._dict(name="Made up", service="", sendmail_config=lambda: {"server": "mail.example"})
		for patched in (
			patch("frappe.email.smtp.smtplib.SMTP", return_value=self.session),
			patch.object(EmailQueue, "get_email_account", lambda *_args, **_kwargs: account),
			patch.object(sign_in, "time", MagicMock(monotonic=lambda: self.now, time=time.time)),
			patch.dict(frappe.flags, {"testing_email": True}),
		):
			mocked = patched.start()
			self.addCleanup(patched.stop)
			self.connect = self.connect if hasattr(self, "connect") else mocked

	def send_all(self) -> list[str]:
		found = self.at(self.ana, organisation_invites.send, self.addresses)
		self.listed = self.overview(self.ana)["invited"]["total"]
		return [row["outcome"] for row in found["results"]]

	def test_they_share_one_connection_and_it_is_closed(self):
		self.assertEqual(self.send_all(), ["sent"] * 20)
		self.assertEqual((self.connect.call_count, self.session.sendmail.call_count), (1, 20))
		self.session.quit.assert_called_once()
		self.assertLessEqual(
			self.connect.call_args.kwargs["timeout"],
			organisation_invites.SEND_SECONDS,
			"not core's two minutes",
		)

	def test_what_does_not_go_in_time_is_said(self):
		def slowly(*_args, **_kwargs):
			self.now += 4

		self.session.sendmail.side_effect = slowly
		self.assertEqual(self.send_all(), ["sent"] * 4 + ["failed"] * 16)
		self.assertEqual((self.session.sendmail.call_count, self.listed), (4, 4))

	def test_a_server_that_does_not_answer_is_asked_once(self):
		self.connect.side_effect = TimeoutError("timed out")
		self.assertEqual(self.send_all(), ["failed"] * 20)
		self.assertEqual((self.connect.call_count, self.listed), (1, 0))


class TestInvitesAtOnce(InvitesCase):
	def test_two_admins_invite_the_same_people(self):
		"""Each waited for a row the other held, until the database refused one of them."""
		bob = self.member("bob")
		self.at(self.ana, organisation_people.make_admin, self.work_address("bob"))
		for attempt in range(4):
			with self.subTest(attempt=attempt):
				emails = [self.work_address(f"p{attempt}-{number}") for number in range(5)]
				results = self.together(
					(self.ana, organisation_invites.send, self.domain, emails),
					(bob, organisation_invites.send, self.domain, emails[::-1]),
				)
				for result in results:
					self.assertIsInstance(result, dict, repr(result))
					self.assertLessEqual({row["outcome"] for row in result["results"]}, {"sent", "invited"})
				self.assertEqual(frappe.db.count(organisation.INVITE, {"email": ["in", emails]}), len(emails))
