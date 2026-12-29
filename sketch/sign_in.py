# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sign in with a 6-digit email code, and the username step that follows any first sign-in.

Frappe's own email login sends a link, and only to accounts that exist. Sketch
sends a code to any address: a new address gets an account when its code is
verified, the same kind of account a GitHub signup gets.

The code lives in Redis, hashed, for 10 minutes. A new code replaces the old
one. Sends and guesses are limited per address and per IP, and wrong guesses per code too.
The username step itself is `sketch.welcome`; this module is its API.

`issue_code` and `use_code` are the code on its own. `sketch.work_email` confirms a second
address with them, so both ways share the limits, the email and the messages.
"""

import copy
import hashlib
import hmac
import re
import secrets
import time
from contextlib import suppress

import frappe
from frappe import _
from frappe.email.doctype.email_queue.email_queue import EmailQueue
from frappe.email.smtp import SMTPServer
from frappe.twofactor import should_run_2fa

from sketch import github_link, organisation, prototype, signup_role, throttle, welcome
from sketch.user_hooks import SYSTEM_USERS, free_username, username_from_email

CODE_LENGTH = 6
#: Where the code goes in an email that is stored. As long as a code, so no line of the message moves.
STAND_IN = "X" * CODE_LENGTH
CODE_SECONDS = 10 * 60
#: The record outlives its code, so a late try reads "expired", not "didn't work".
RECORD_SECONDS = 60 * 60
#: Wrong guesses before the code is thrown away.
MAX_TRIES = 5
#: /login locks Resend for as long.
RESEND_SECONDS = 30
#: To one address, for one connection. Somebody else asking for codes to it leaves these alone.
SENDS_PER_EMAIL_HOUR = 5
#: To one address, whoever asks.
SENDS_PER_EMAIL_HOUR_ANYWHERE = 20
#: Guesses at the codes of one address, whoever makes them: what five codes of `MAX_TRIES` allow. One connection gets
#: fewer, so it cannot use up them all.
GUESSES_PER_EMAIL_HOUR_ANYWHERE = 25
GUESSES_PER_EMAIL_HOUR = 15
#: An office shares one IP, so these stay far above what one person needs.
SENDS_PER_IP_HOUR = 100
VERIFIES_PER_IP_HOUR = 300

HOUR = 60 * 60

#: A PNG of sketch-logo.svg at three times the size it shows at: Gmail shows no SVG.
LOGO = "/assets/sketch/images/sketch-logo.png"


@frappe.whitelist(allow_guest=True, methods=["POST"])
def send_code(email: str) -> dict:
	"""Email a fresh code to `email`, new or existing. Returns the address and the seconds until Resend."""
	return issue_code(clean_email(email))


@frappe.whitelist(allow_guest=True, methods=["POST"])
def verify_code(email: str, code: str, github: bool = False) -> dict:
	"""Sign in with the code from the email. Makes the account for a new address. Returns `{redirect}`.

	`github`: a GitHub sign-in opened this step, so the id that waits for the code is linked (`sketch.github_link`).
	"""
	refuse_other_sites()
	email = clean_email(email)
	use_code(email, code)

	# An address confirmed as somebody's work email signs in to their account, never to a second one.
	name = organisation.account_of(email)
	if name and (name in SYSTEM_USERS or not frappe.db.get_value("User", name, "enabled")):
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)

	name = name or _make_user(email)
	if should_run_2fa(name):
		# `login_as` below never asks for the second step, so a code alone would skip it. An account made just now has the
		# roles that can ask for one too, and goes again with this refusal.
		frappe.throw(
			_("This account needs a second step to sign in, so an email code is not enough."),
			frappe.PermissionError,
		)

	organisation.confirm(name, email, organisation.CODE)
	if github:
		github_link.link(name, email)
	else:
		github_link.forget()
	frappe.local.login_manager.login_as(name)
	return {"redirect": welcome.landing(name)}


def require_exact_address(login_manager) -> None:
	"""The first `on_login` hook: refuse an address the database matches with an account spelled differently.

	Core finds the User with the address the provider sent, and the database compares it loosely. It then
	signs in with the address as sent, whichever URL, provider or emailed link the sign-in came through,
	so this one place covers those. Not an invitation from Desk, which core accepts before it signs in, or
	LDAP, which signs in with the name it found: Sketch uses neither. It runs before core makes the session or commits, so what core
	wrote on the account so far (the social login row) is rolled back with the refusal.
	"""
	sent = login_manager.user or ""
	found = frappe.db.get_value("User", sent, "name")
	if found and found.lower() != sent.lower():
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)


# ------------------------------------------------------------------ the code


def issue_code(email: str, holder: str = "") -> dict:
	"""Email a fresh code to `email`. Returns the address and the seconds until Resend.

	`holder` is the signed-in person confirming the address. Their code works for them alone: it
	does not sign anybody in, and a sign-in code does not confirm an address.
	"""
	_limit_sends(email)

	slot = _slot(email, holder)
	if not _send_fresh_code(email, slot, code_words(confirming=bool(holder))):
		# Nothing was sent, so nothing waits for it.
		frappe.cache.delete_value([_key("code", slot), _key("wait", _from_here(email))])
		# Core's own words, "Invalid Outgoing Mail Server", are for an admin: they stay on the Email Queue row.
		frappe.clear_messages()
		frappe.throw(_("Sketch can't send email right now. Try again later."), frappe.ValidationError)
	return {"email": email, "resend_in": RESEND_SECONDS}


def _send_fresh_code(email: str, slot: str, words: dict) -> bool:
	"""False when the email did not go out: no outgoing email on the site, a wrong password, a mail server that is down.

	An answer and not an exception: a site in developer mode writes the variables of every step an
	exception went through to its Error Log, and the code is one of them.
	"""
	code = f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"
	frappe.cache.set_value(
		_key("code", slot),
		{"hash": _hash(email, code), "expires": time.time() + CODE_SECONDS},
		expires_in_sec=RECORD_SECONDS,
	)
	frappe.cache.delete_value(_key("tries", slot))
	try:
		_send_email(email, code, words)
	except Exception:
		return False
	return True


def use_code(email: str, code: str, holder: str = "") -> None:
	"""Raise the message the page shows, unless `code` is the live one. A match uses it up."""
	if not throttle.allow(f"sign-in-verify-ip|{frappe.local.request_ip}", VERIFIES_PER_IP_HOUR, HOUR):
		_refuse_rate(_("Too many tries. Wait a while and try again."))

	_check_code(email, (code or "").strip(), _slot(email, holder))


@frappe.whitelist(methods=["GET"])
def get_welcome() -> dict:
	"""What /welcome opens with: `{username, full_name, user_image, available, message, suggestions}`."""
	return welcome.prefill(signed_in_user())


@frappe.whitelist(methods=["GET"])
def check_username(username: str) -> dict:
	"""`{available, message, suggestions}` for a username the signed-in person typed.

	The suggestions start from their name.
	"""
	user = signed_in_user()
	return welcome.check(user, username, frappe.db.get_value("User", user, "full_name") or "")


@frappe.whitelist(methods=["POST"])
def finish_welcome(username: str, full_name: str, user_image: str | None = None) -> dict:
	"""Save the username step. Returns `{redirect}`: My prototypes."""
	return welcome.finish(signed_in_user(), username, full_name, user_image)


def _check_code(email: str, code: str, slot: str) -> None:
	record = frappe.cache.get_value(_key("code", slot))
	if not record:
		frappe.throw(_("That code didn't work"), frappe.ValidationError)

	if time.time() > record["expires"]:
		frappe.throw(_("That code expired"), frappe.ValidationError)

	if not (
		throttle.allow(f"sign-in-guess|{_from_here(email)}", GUESSES_PER_EMAIL_HOUR, HOUR)
		and throttle.allow(f"sign-in-guess|{email}", GUESSES_PER_EMAIL_HOUR_ANYWHERE, HOUR)
	):
		_refuse_rate(_("Too many tries. Wait a while and try again."))

	# One atomic count, so guesses sent at once cannot share a try.
	tries_key = frappe.cache.make_key(_key("tries", slot))
	tries = frappe.cache.incrby(tries_key, 1)
	frappe.cache.expire(tries_key, RECORD_SECONDS)
	if tries > MAX_TRIES:
		frappe.cache.delete_value(_key("code", slot))
		frappe.throw(_("Too many tries. Send a new code."), frappe.ValidationError)

	if not hmac.compare_digest(record["hash"], _hash(email, code)):
		frappe.throw(_("That code didn't work"), frappe.ValidationError)

	frappe.cache.delete_value([_key("code", slot), _key("tries", slot)])


def _limit_sends(email: str) -> None:
	"""One send per address and IP per RESEND_SECONDS, and hourly caps for the two together and for each alone."""
	if not throttle.allow(f"sign-in-send-ip|{frappe.local.request_ip}", SENDS_PER_IP_HOUR, HOUR):
		_refuse_rate(_("Too many codes asked for. Try again later."))

	wait = frappe.cache.make_key(_key("wait", _from_here(email)))
	if not frappe.cache.set(wait, 1, ex=RESEND_SECONDS, nx=True):
		_refuse_rate(_("Wait a few seconds before asking for another code."))

	# Its own limit first: past it, a connection no longer counts towards everybody's.
	if not (
		throttle.allow(f"sign-in-send|{_from_here(email)}", SENDS_PER_EMAIL_HOUR, HOUR)
		and throttle.allow(f"sign-in-send|{email}", SENDS_PER_EMAIL_HOUR_ANYWHERE, HOUR)
	):
		_refuse_rate(_("Too many codes for this email. Try again in an hour."))


def code_words(confirming: bool) -> dict:
	"""What the email says around the code. `confirming`: a signed-in person adds a work email, so it signs nobody in."""
	lasts = _("It works for {0} minutes.").format(CODE_SECONDS // 60)
	if confirming:
		return {
			"heading": _("Confirm your work email"),
			"detail": f"{_('Enter it in Sketch.')} {lasts}",
			"foot": _("Didn't ask for this? Ignore this email. Nothing changes on any account."),
			"lasts": lasts,
		}
	return {
		"heading": _("Your Sketch code"),
		"detail": f"{_('Enter it to sign in.')} {lasts}",
		"foot": _("Didn't ask for a code? Ignore this email. Nobody can sign in without it."),
		"lasts": lasts,
	}


def _send_email(email: str, code: str, words: dict) -> None:
	"""The code in Sketch's own email (`templates/emails/sketch_code`). Raises when it did not go out."""
	send_now(
		email,
		subject=_("{0} is your Sketch code").format(STAND_IN),
		template="sketch_code",
		args={**words, "code": STAND_IN},
		code=code,
	)


class CodeEmail(EmailQueue):
	"""An email whose stored row has `STAND_IN` where the code goes. The copy in memory, which goes out, has the code.

	The code is a password for 10 minutes, and core commits the row before it sends. Its own
	`redact_message_after_send` is no help: it works after a send that succeeded, and keeps the subject.
	"""

	def __init__(self, name: str, code: str):
		self._code = code
		super().__init__(self.DOCTYPE, name)

	def load_from_db(self):
		"""Here because a newer core reads the row again just before it sends."""
		super().load_from_db()
		# The body is quoted-printable, which may end a line, "=", between any two characters.
		stand_in = r"(?:=\r?\n)?".join(STAND_IN)
		self.message = re.sub(stand_in, self._fill, self.message)
		return self

	def _fill(self, found: re.Match) -> str:
		digits = iter(self._code)
		return re.sub(STAND_IN[0], lambda _letter: next(digits), found.group())

	def update_db(self, commit=False, **values):
		"""What went wrong is stored too, and a mail server may quote the subject it refused."""
		values = {
			field: value.replace(self._code, STAND_IN) if isinstance(value, str) else value
			for field, value in values.items()
		}
		super().update_db(commit=commit, **values)

	def get_email_account(self, raise_error=False):
		"""Without the copy core would put in the account's Sent folder. The account is shared, so a copy of it."""
		account = copy.copy(super().get_email_account(raise_error))
		account.append_emails_to_sent_folder = 0
		return account


class MailRun:
	"""Several emails over one connection to the mail server, and none of them later than `seconds` from now.

	Core opens a connection for each and waits two minutes for a server that does not answer.
	"""

	def __init__(self, seconds: float):
		self.ends = time.monotonic() + seconds
		self.server = None

	def __enter__(self):
		return self

	def __exit__(self, *_error) -> None:
		if self.server:
			self._wait_at_most(1)
			# The emails are out. A server that is rude about goodbye changes nothing.
			with suppress(Exception):
				self.server.quit()

	def is_over(self) -> bool:
		return time.monotonic() >= self.ends

	def server_for(self, queue):
		"""What `EmailQueue.send` sends with. None for an account that uses no mail server (Frappe Mail)."""
		account = queue.get_email_account(raise_error=True)
		if account.service == "Frappe Mail":
			return None
		if not self.server:
			# Not `account.get_smtp_server()`: that one is shared, and so would its shorter wait be.
			self.server = SMTPServer(**account.sendmail_config())
		# At least a second, so an email that starts in time has a chance.
		self._wait_at_most(max(self.ends - time.monotonic(), 1))
		return self.server

	def _wait_at_most(self, seconds: float) -> None:
		self.server.timeout = seconds
		if self.server._session and self.server._session.sock:
			self.server._session.sock.settimeout(seconds)


def send_now(
	email: str, subject: str, template: str, args: dict, code: str = "", run: MailRun | None = None
) -> None:
	"""One of Sketch's own emails, from the site's default outgoing account. Raises when it did not go out.

	Sent here, not by the queue or `now=True`: both try after the answer is settled, so the page would say "We sent a
	code" about an email that never left. With `run`, over its connection and in its time. `code` goes where
	`STAND_IN` is, and is stored nowhere.
	"""
	queue = frappe.sendmail(
		recipients=[email],
		subject=subject,
		template=template,
		args={**args, "logo": prototype.site_url() + LOGO},
		# The template is the whole page, so neither Frappe's frame nor its styles go around it.
		raw_html=True,
		add_css=False,
		add_unsubscribe_link=False,
	)
	if code:
		queue = CodeEmail(queue.name, code)
	try:
		queue.send(smtp_server_instance=run.server_for(queue) if run else None)
		if queue.get_db_value("status") != "Sent":
			raise frappe.OutgoingEmailError("Outgoing email is muted or suspended")
	except Exception:
		# Or the queue would retry it later, when the code is dead.
		queue.update_status("Error", commit=True)
		raise


def _make_user(email: str) -> str:
	"""A new account for `email`, made the way a GitHub signup is (`frappe/utils/oauth.py`).

	Core needs a first name, so it is the local part until the username step asks for one.
	"""
	username = free_username(username_from_email(email))
	user = frappe.new_doc("User")
	user.update(
		{
			"email": email,
			"first_name": email.split("@", 1)[0],
			"username": username,
			"enabled": 1,
			"new_password": frappe.generate_hash(),
			"user_type": "Website User",
			"send_welcome_email": 0,
		}
	)
	for role in signup_role.roles():
		user.append("roles", {"role": role})
	user.flags.ignore_permissions = True
	user.flags.no_welcome_mail = True
	user.insert()
	return user.name


# ------------------------------------------------------------------ helpers


def clean_email(email: str | None) -> str:
	"""One plain address, in lowercase: no list and no "Name <address>".

	A list would send the code to every address in it, and whoever reads the first would prove the last.

	Plain only (`organisation.is_plain`), so a code never opens the account of a mailbox that is only spelled alike.
	"""
	value = (email or "").strip().lower()
	if not organisation.is_plain(value):
		frappe.throw(_("Enter a valid email address."), frappe.ValidationError)
	return value


def _hash(email: str, code: str) -> str:
	return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


def _slot(email: str, holder: str) -> str:
	"""Where a code waits: under the address, and under the person too when they are confirming it."""
	return f"{email}|{holder}" if holder else email


def _from_here(email: str) -> str:
	"""The address and the connection asking, for a limit that nobody else can use up."""
	return f"{email}|{frappe.local.request_ip}"


def _key(kind: str, email: str) -> str:
	return f"sketch-sign-in|{kind}|{email}"


def _refuse_rate(message: str) -> None:
	frappe.throw(message, frappe.RateLimitExceededError)


def refuse_other_sites() -> None:
	"""Take a JSON body and nothing else, for a call that signs somebody in.

	A form on any page can send the other kinds here, with the code and address of whoever wrote the page. The person
	who presses its button would then be in that account, and what they do next with it. A browser sends JSON to another
	site only after asking it, and Sketch says no. In here, so it holds for every URL that names the function.
	"""
	request = getattr(frappe.local, "request", None)
	if request and not (request.is_json and request.get_data()):
		frappe.throw(_("Invalid Request"), frappe.ValidationError)


def signed_in_user() -> str:
	"""The session user. A Guest has no profile to read or change."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Sign in to use Sketch"), frappe.PermissionError)
	return user
