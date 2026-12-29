# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Which browser left for GitHub, and a GitHub sign-in that waits for an email code.

GitHub's callback counts only in the browser that pressed "Continue with GitHub" (`start`,
`started_here`). Frappe's `state` alone does not say so: a link holding an attacker's own `state` and
`code` works in any browser on an older Frappe, and would sign the person who opens it in to the
attacker's account.

GitHub names the work address of an account that does not hold this GitHub id
(`sketch.github_sign_in.needs_code`). /login then opens on its code step with the address filled in.
The right code signs the person in, and links the id so that GitHub opens the account next time.

The link is what somebody could steal: an attacker whose GitHub still lists the address would like its
owner to type the code while the attacker's id waits. So the id is linked only when all of these hold.

- This browser pressed "Continue with GitHub" itself.
- The code is entered in this browser, for this address, at the step GitHub opened. A person who comes to
  /login later on the same computer starts without it (`address_once`).
- The account has no GitHub id yet, and no other account has this one.

In any other case the code signs them in and links nothing. The id waits on the server, under a random
value in an HttpOnly cookie. It is never in the address or the page.
"""

import hashlib
import hmac
from urllib.parse import parse_qs, urlparse

import frappe

PROVIDER = "github"
COOKIE = "sketch_github"
BROWSER_COOKIE = "sketch_github_browser"
#: As long as Frappe keeps its `state`, and as long as a code works.
SECONDS = 10 * 60


def start(authorize_url: str) -> None:
	"""This browser is leaving for GitHub. Remember which `state` it left with."""
	state = parse_qs(urlparse(authorize_url).query).get("state", [""])[0]
	# One secret for every press: a second tab, or a press after Back, must leave the first able to return.
	secret = _cookie(BROWSER_COOKIE) or frappe.generate_hash(length=32)
	_set_cookie(BROWSER_COOKIE, secret)
	frappe.cache.set_value(_key("start", state), _hash(secret), expires_in_sec=SECONDS)


def started_here(state: str) -> bool:
	"""Did this browser leave for GitHub with `state`? Answers once."""
	key = _key("start", state)
	expected = frappe.cache.get_value(key)
	frappe.cache.delete_value(key)
	return bool(expected) and hmac.compare_digest(expected, _hash(_cookie(BROWSER_COOKIE)))


def hold(email: str, info: dict) -> None:
	"""Keep the address the next /login asks a code for, and the GitHub id the code may link."""
	record = {"email": email}
	if info.get("id"):
		record["github"] = {"userid": str(info["id"]), "username": info.get("login")}
	_write(_new_secret(), record)


def address_once() -> str:
	"""The address /login opens its code step for, or "". A second /login is a new visit and forgets it."""
	record = _read()
	if not record or record.get("shown"):
		forget()
		return ""
	_write(_secret(), {**record, "shown": True})
	return record["email"]


def link(user: str, email: str) -> None:
	"""Give `user` the GitHub id that waits in this browser. The caller has just used the code sent to `email`."""
	record = _read()
	forget()
	github = record.get("github") if record and record["email"] == email else None
	if not github or is_held(github["userid"]):
		return

	doc = frappe.get_doc("User", user, for_update=True)
	if doc.get_social_login_userid(PROVIDER):
		return
	# The same write core makes when GitHub opens an account for the first time.
	doc.set_social_login_userid(PROVIDER, **github)
	doc.flags.ignore_permissions = True
	doc.flags.no_welcome_mail = True
	doc.save()


def forget() -> None:
	if _secret():
		frappe.cache.delete_value(_key("wait", _hash(_secret())))


def is_held(github_id: int | str, user: str | None = None) -> bool:
	"""Does an account, or `user` when given, hold this GitHub id?"""
	filters = {"parenttype": "User", "provider": PROVIDER, "userid": str(github_id)}
	return bool(frappe.db.exists("User Social Login", {**filters, **({"parent": user} if user else {})}))


def _read() -> dict | None:
	return frappe.cache.get_value(_key("wait", _hash(_secret()))) if _secret() else None


def _write(secret: str, record: dict) -> None:
	frappe.cache.set_value(_key("wait", _hash(secret)), record, expires_in_sec=SECONDS)


def _secret() -> str:
	return _cookie(COOKIE)


def _new_secret() -> str:
	"""A new one at every step, so a value from an earlier attempt opens nothing."""
	secret = frappe.generate_hash(length=32)
	_set_cookie(COOKIE, secret)
	return secret


def _cookie(name: str) -> str:
	request = getattr(frappe.local, "request", None)
	return (request.cookies.get(name) if request else None) or ""


def _set_cookie(name: str, value: str) -> None:
	# Lax lets it ride the top-level GET back from GitHub.
	frappe.local.cookie_manager.set_cookie(name, value, max_age=SECONDS, httponly=True, samesite="Lax")


def _hash(secret: str) -> str:
	return hashlib.sha256(secret.encode()).hexdigest()


def _key(kind: str, value: str) -> str:
	return f"sketch-github-{kind}|{value}"
