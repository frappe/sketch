# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Emailing colleagues the join link (`sketch.organisation_invites`): to whom, how often, and what the email can say."""

import email
import email.policy
import html
import re
from unittest.mock import patch

import frappe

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
		found = self.call(user or self.ana, organisation_invites.send, emails)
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
		line = f"Only @{self.domain} emails can join. Invite others to a prototype instead."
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
					call=lambda bad=bad: self.call(self.ana, organisation_invites.send, [bad]),
				)
		self.assertEqual((self.mails, self.waiting()), ([], []))

	def test_twenty_at_a_time(self):
		self.assert_refused(
			"Invite 20 people at a time.", call=lambda: self.send(*[f"p{n}" for n in range(21)])
		)
		self.assert_refused("Enter an email address.", call=lambda: self.send())
		self.assertEqual(set(self.send(*[f"p{n}" for n in range(20)]).values()), {"sent"})

	def test_an_invite_goes_when_the_address_joins_by_any_way(self):
		self.send("code", "github", "other")
		self.confirm_as(self.existing_user("one"), self.work_address("code"))
		organisation.confirm(self.existing_user("two"), self.work_address("github"), organisation.GITHUB)
		self.assertEqual(self.waiting(), ["other"])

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

	def test_resend_and_cancel(self):
		self.send("new")
		email = self.work_address("new")
		frappe.db.set_value(organisation.INVITE, email, "sent_on", "2026-01-01 10:00:00")
		found = self.call(self.ana, organisation_invites.resend, email)
		self.assertEqual(found["outcome"], "sent")
		self.assertRegex(found["invited"]["rows"][0]["sent"], NOW)
		self.assertEqual(len(self.mails), 2)

		self.assertEqual(self.call(self.ana, organisation_invites.cancel, email)["invited"]["total"], 0)
		self.assert_refused(
			"That invite was cancelled.",
			frappe.DoesNotExistError,
			lambda: self.call(self.ana, organisation_invites.resend, email),
		)
		self.assertEqual(len(self.mails), 2)


class TestLimits(InvitesCase):
	def test_one_address_is_not_mailed_over_and_over(self):
		"""Not by resending, not by cancelling and inviting again, and not by a second admin."""
		self.send("new")
		email = self.work_address("new")
		self.call(self.ana, organisation_invites.resend, email)
		self.call(self.ana, organisation_invites.cancel, email)
		self.assertEqual(self.send("new"), {"new": "sent"})
		bob = self.member("bob")
		self.call(self.ana, organisation_people.make_admin, self.work_address("bob"))
		self.assertEqual(self.call(bob, organisation_invites.resend, email)["outcome"], "limit")
		self.assertEqual(len(self.mails), organisation_invites.PER_ADDRESS_DAY)
		self.assertEqual(self.waiting(), ["new"], "it is still invited")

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
			outcome = self.call(self.ana, organisation_invites.send, [address])["results"][0]["outcome"]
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
			self.assertIn(f"Sign in with {self.work_address('new')}.", body)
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
		with patch(QUEUE_SEND, side_effect=OSError("connection refused")) as send:
			found = self.call(self.ana, organisation_invites.send, addresses)
		self.assertEqual([row["outcome"] for row in found["results"]], ["failed"] * 3)
		self.assertEqual(send.call_count, 1, "the rest would only wait for the same server")
		self.assertEqual(found["invited"]["total"], 0)
		self.assertEqual(frappe.get_message_log(), [])
		row = frappe.get_all("Email Queue Recipient", {"recipient": addresses[0]}, pluck="parent")[0]
		self.assertEqual(frappe.db.get_value("Email Queue", row, "status"), "Error", "it is not retried")

	def test_an_email_that_never_went_out_does_not_use_up_the_address(self):
		address = self.work_address("one")
		with patch(QUEUE_SEND, side_effect=OSError("connection refused")):
			for _again in range(organisation_invites.PER_ADDRESS_DAY + 1):
				found = self.call(self.ana, organisation_invites.send, [address])
				self.assertEqual(found["results"][0]["outcome"], "failed")
		with patch.object(sign_in, "send_now"):
			found = self.call(self.ana, organisation_invites.send, [address])
		self.assertEqual(found["results"][0]["outcome"], "sent")

	def test_a_site_with_no_outgoing_email_is_said_too(self):
		with patch.object(frappe, "sendmail", side_effect=frappe.OutgoingEmailError("no account")):
			found = self.call(self.ana, organisation_invites.send, [self.work_address("one")])
		self.assertEqual((found["results"][0]["outcome"], found["invited"]["total"]), ("failed", 0))
