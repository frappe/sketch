# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A live code is in the email the person gets, and in nothing Sketch or Frappe stores.

The whole send runs, down to the SMTP connection, which is stood in for: no email leaves. Then every row, cache
value and log line written since is read, whichever table or file it is in.
"""

import email
import email.policy
import glob
import os
import smtplib
from unittest.mock import patch

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.email.doctype.email_queue.email_queue import EmailQueue
from frappe.tests import IntegrationTestCase
from frappe.utils import get_bench_path, now
from frappe.utils.error import log_error_snapshot

from sketch import sign_in
from sketch.tests import utils

#: What a stored email has where the code goes.
STAND_IN = "XXXXXX"


class MailServer:
	"""What `smtplib.SMTP` is to Frappe. It keeps what it is sent, or refuses it and quotes the subject."""

	def __init__(self, case: "TestCodeStorage"):
		self.case = case
		self.sent = []
		self.refuses = False
		self.stored_while_sending = None

	def sendmail(self, from_addr, to_addrs, msg, **_options):
		self.sent.append(email.message_from_bytes(msg, policy=email.policy.default))
		self.stored_while_sending = self.case.places_with(self.case.code)
		if self.refuses:
			raise smtplib.SMTPDataError(550, f"refused: {self.sent[-1]['Subject']}".encode())

	def noop(self):
		return (250, b"")

	def has_extn(self, _name):
		return False

	def ehlo(self):
		pass

	quit = close = ehlo


class TestCodeStorage(IntegrationTestCase):
	def setUp(self):
		self.code = "407193"
		self.email = f"{utils.PREFIX}-store-{frappe.generate_hash(length=6)}@example.com"
		self.server = MailServer(self)
		self.connect = self.put(patch("frappe.email.smtp.smtplib.SMTP", return_value=self.server))
		self.put(patch.object(sign_in.secrets, "randbelow", return_value=int(self.code)))
		frappe.flags.testing_email = True
		self.addCleanup(frappe.flags.pop, "testing_email")
		# Developer mode, where Frappe logs every refusal, with the variables of each step in it.
		mail = {"mail_server": "127.0.0.1", "mail_port": 1, "disable_mail_smtp_authentication": 1}
		self.put(patch.dict(frappe.local.conf, {**mail, "developer_mode": 1}))
		# Frappe keeps the account it found, and that account its connection: each test's own, and none after.
		self.put(patch.object(frappe.local, "outgoing_email_account", {}, create=True))
		before = getattr(frappe.local, "request_ip", None)
		frappe.local.request_ip = f"test-{frappe.generate_hash(length=10)}"
		self.addCleanup(setattr, frappe.local, "request_ip", before)

		self.addCleanup(self.clean_up)
		frappe.db.commit()
		self.began = now()
		self.log_sizes = {path: os.path.getsize(path) for path in self.log_files()}

	def put(self, stand_in):
		self.addCleanup(stand_in.stop)
		return stand_in.start()

	def clean_up(self) -> None:
		for name in self.rows():
			frappe.delete_doc("Email Queue", name, force=True)
		frappe.db.delete("Error Log", {"creation": [">=", self.began]})
		frappe.cache.delete_keys(f"sketch-sign-in|*|{self.email}")
		frappe.cache.delete_value("insert_queue_for_Error Log")
		frappe.db.commit()

	def rows(self) -> list[str]:
		return frappe.get_all("Email Queue Recipient", {"recipient": self.email}, pluck="parent")

	def log_files(self) -> list[str]:
		folders = (os.path.join(get_bench_path(), "logs"), frappe.get_site_path("logs"))
		return [path for folder in folders for path in glob.glob(f"{folder}/*.log")]

	# ------------------------------------------- reading everything

	def places_with(self, text: str) -> list[str]:
		"""Every place that holds `text` and was written since the test began."""
		return self.tables_with(text) + self.cache_with(text) + self.logs_with(text)

	def tables_with(self, text: str) -> list[str]:
		found = []
		for table in frappe.db.get_tables(cached=False):
			dated = (
				"where modified >= %(began)s" if "modified" in frappe.db.get_db_table_columns(table) else ""
			)
			for row in frappe.db.sql(f"select * from `{table}` {dated}", {"began": self.began}, as_dict=True):
				found += [
					f"{table}.{field}"
					for field, value in row.items()
					if isinstance(value, str) and text in value
				]
		return found

	def cache_with(self, text: str) -> list[str]:
		wanted, found = text.encode(), []
		for key in frappe.cache.scan_iter(match=frappe.cache.make_key("") + b"*"):
			kind = frappe.cache.type(key)
			if kind == b"string":
				values = [frappe.cache.get(key) or b""]
			elif kind == b"list":
				values = frappe.cache.execute_command("LRANGE", key, 0, -1)
			elif kind == b"hash":
				values = frappe.cache.execute_command("HGETALL", key).values()
			else:
				continue
			found += [f"cache {key.decode()}" for value in values if wanted in value]
		return found

	def logs_with(self, text: str) -> list[str]:
		found = []
		for path in self.log_files():
			with open(path, "rb") as log:
				log.seek(self.log_sizes.get(path, 0))
				if text.encode() in log.read():
					found.append(path)
		return found

	# ------------------------------------------- the sends

	def ask(self, holder: str = "") -> None:
		sign_in.issue_code(self.email, holder)

	def ask_and_be_refused(self, holder: str = "") -> None:
		"""And the refusal is logged, as a request's is."""
		try:
			self.ask(holder)
		except frappe.ValidationError as refusal:
			self.assertIn("Sketch can't send email right now", str(refusal))
			log_error_snapshot(refusal)
			frappe.db.commit()
		else:
			self.fail("it said a code was sent")

	def assert_stored_nowhere(self) -> None:
		self.assertEqual(self.places_with(self.code), [])
		self.assertEqual(self.server.stored_while_sending, [])

	def assert_arrived_whole(self) -> None:
		self.assertEqual(len(self.server.sent), 1)
		message = self.server.sent[0]
		self.assertEqual(message["Subject"], f"{self.code} is your Sketch code")
		for kind in ("html", "plain"):
			body = message.get_body((kind,)).get_content()
			self.assertEqual((body.count(self.code), body.count(STAND_IN)), (1, 0), kind)

	def test_the_reading_finds_what_is_there(self):
		"""Or the tests below would pass on a code that is stored."""
		frappe.log_error(title="held", message=f"a code {self.code}\n")
		frappe.cache.set_value(f"sketch-sign-in|x|{self.email}", self.code, expires_in_sec=60)
		path = os.path.join(get_bench_path(), "logs", "sketch-code-storage-test.log")
		self.addCleanup(os.remove, path)
		with open(path, "w") as log:
			log.write(self.code)
		places = " ".join(self.places_with(self.code))
		for place in ("tabError Log.error", "cache ", path):
			self.assertIn(place, places)

	def test_a_code_that_was_sent_is_stored_nowhere(self):
		for holder in ("", "Administrator"):
			with self.subTest(holder=holder):
				self.server.sent.clear()
				frappe.cache.delete_value(sign_in._key("wait", sign_in._from_here(self.email)))
				self.ask(holder)
				self.assert_arrived_whole()
				self.assert_stored_nowhere()
		self.assertEqual(
			{frappe.db.get_value("Email Queue", name, "status") for name in self.rows()}, {"Sent"}
		)

	def test_a_code_the_mail_server_refused_is_stored_nowhere(self):
		self.server.refuses = True
		self.ask_and_be_refused()
		self.assert_arrived_whole()
		self.assert_stored_nowhere()
		status, error = frappe.db.get_value("Email Queue", self.rows()[0], ["status", "error"])
		self.assertEqual(status, "Error")
		self.assertIn(f"refused: {STAND_IN} is your Sketch code", error, "the reason is kept")
		self.assertTrue(frappe.cache.exists("insert_queue_for_Error Log"), "the refusal was logged")

	def test_nor_one_no_mail_server_took(self):
		self.connect.side_effect = ConnectionRefusedError("refused")
		self.ask_and_be_refused()
		self.assertEqual(self.places_with(self.code), [])

	def test_no_copy_goes_to_the_sent_folder(self):
		"""Of an account that keeps one, and that others read. Frappe logs the message when that fails."""
		find = EmailQueue.get_email_account

		def keeps_copies(queue, *args, **kwargs):
			account = find(queue, *args, **kwargs)
			account.append_emails_to_sent_folder = 1
			return account

		with (
			patch.object(EmailQueue, "get_email_account", keeps_copies),
			patch.object(EmailAccount, "append_email_to_sent_folder") as append,
		):
			self.ask()
		self.assert_arrived_whole()
		append.assert_not_called()

	def test_a_core_that_reads_the_row_again_still_sends_the_code(self):
		send = EmailQueue.send

		def reads_again(queue, *args, **kwargs):
			queue.reload()
			send(queue, *args, **kwargs)

		with patch.object(EmailQueue, "send", reads_again):
			self.ask()
		self.assert_arrived_whole()
		self.assert_stored_nowhere()

	def test_a_line_that_ends_inside_the_stand_in_is_filled_too(self):
		self.ask()
		row = self.rows()[0]
		frappe.db.set_value("Email Queue", row, "message", "a XXX=\r\nXXX b X=\nXXXXX c XXXXXX")
		self.assertEqual(sign_in.CodeEmail(row, self.code).message, "a 407=\r\n193 b 4=\n07193 c 407193")
