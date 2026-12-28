# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The last step of signing in with GitHub or Google: which account, and which addresses it proved.

Core does the sign-in (`frappe.utils.oauth`). The two callbacks take core's place in
`override_whitelisted_methods` (GitHub's is `sketch.github_sign_in`) and end in `finish` here,
to do what core does not:

- An address somebody confirmed as their work email (`sketch.work_email`) signs in to their
  account. Core looks at `User.email` only, and would make a second account.
- The work addresses the provider has verified are kept (`sketch.organisation`), so most
  people never have to confirm one.

An address the provider does not mark verified is never used, and one that is not plain
(`organisation.is_plain`) never reaches core, which finds the User by it.
"""

import json

import frappe
from frappe import _
from frappe.utils.oauth import get_info_via_oauth, login_oauth_user

from sketch import organisation
from sketch.user_hooks import SYSTEM_USERS


@frappe.whitelist(allow_guest=True)
def login_via_google(code: str, state: str) -> None:
	"""Google's callback. Google gives one address, and says whether it is verified."""
	info = get_info_via_oauth("google", code, decoder=lambda body: json.loads(bytes(body).decode("utf-8")))
	finish("google", "Google", info, state)


def finish(
	provider: str,
	source: str,
	info: dict,
	state: str,
	account: str | None = None,
	others: list[str] | None = None,
) -> None:
	"""Sign in with core, then keep the addresses the provider has verified.

	`account` is the User the callback already knows this person by, and beats any address.
	`others` are verified addresses besides `info["email"]`.
	"""
	email = (info.get("email") or "").lower()
	verified = []
	if email and info.get("email_verified") is True:
		verified = [email, *(one for one in others or [] if one != email)]
		account = account or organisation.account_of(email)
	if account in SYSTEM_USERS or (email and not account and not organisation.is_plain(email)):
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)
	account = account or email

	# Core finds the User by this value.
	login_oauth_user({**info, "email": account}, provider=provider, state=state)

	# Core refuses a stale or forged `state` and signs nobody in. The session may then be somebody
	# else's, who must not be given these addresses.
	if frappe.session.user != account:
		return

	for address in verified:
		organisation.confirm(account, address, source)
	# The callback is a GET, which Frappe does not commit.
	frappe.db.commit()
