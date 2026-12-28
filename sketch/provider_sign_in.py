# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Signing in with GitHub or Google, and what each says about the person's email addresses.

Core does the sign-in (`frappe.utils.oauth`). These two methods take core's place in
`override_whitelisted_methods` to do what core does not:

- An address somebody confirmed as their work email (`sketch.work_email`) signs in to their
  account. Core looks at `User.email` only, and would make a second account.
- The work addresses the provider has verified are kept (`sketch.organisation`), so most
  people never have to confirm one. GitHub lists every address of the account, each with its
  own `verified`, under the `user:email` permission Sketch asks for already.

An address the provider does not mark verified is never used.
"""

import json

import frappe
from frappe.utils.oauth import get_info_via_oauth, get_oauth2_flow, login_oauth_user

from sketch import organisation

GITHUB = "GitHub"
GOOGLE = "Google"


@frappe.whitelist(allow_guest=True)
def login_via_github(code: str, state: str) -> None:
	"""GitHub's callback."""
	from rauth.utils import parse_utf8_qsl

	answer = {}

	def keep_token(body):
		# The default decoder. Core drops the token once it has the profile, and the addresses need it too.
		answer.update(parse_utf8_qsl(body))
		return answer

	info = get_info_via_oauth("github", code, decoder=keep_token)
	_sign_in("github", GITHUB, info, _github_addresses(answer.get("access_token")), state)


@frappe.whitelist(allow_guest=True)
def login_via_google(code: str, state: str) -> None:
	"""Google's callback. Google gives one address, and says whether it is verified."""
	info = get_info_via_oauth("google", code, decoder=lambda body: json.loads(bytes(body).decode("utf-8")))
	_sign_in("google", GOOGLE, info, [], state)


def _sign_in(provider: str, source: str, info: dict, verified: list[str], state: str) -> None:
	email = account = (info.get("email") or "").lower()
	if email and info.get("email_verified") is True:
		verified = [email, *(one for one in verified if one != email)]
		account = organisation.account_of(email) or email

	login_oauth_user({**info, "email": account}, provider=provider, state=state)

	# Core refuses a stale or forged `state` and signs nobody in. The session may then be somebody
	# else's, who must not be given these addresses.
	if frappe.session.user != account:
		return

	for address in verified:
		organisation.confirm(account, address, source)
	# The callback is a GET, which Frappe does not commit.
	frappe.db.commit()


def _github_addresses(token: str | None) -> list[str]:
	"""Every address GitHub has verified for this person. Empty when GitHub does not answer: sign-in goes on."""
	try:
		rows = (
			get_oauth2_flow("github").get_session(token).get("/user/emails", params={"per_page": 100}).json()
		)
		return [row["email"].lower() for row in rows if row.get("verified") is True]
	except Exception:
		frappe.logger("sketch").error("could not read GitHub's email addresses", exc_info=True)
		return []
