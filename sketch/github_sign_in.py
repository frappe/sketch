# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""GitHub sign-in that knows a person by their GitHub account id, not only by their email.

Frappe looks for the User by email alone, so someone who changes their email on
GitHub got a second, empty account. `override_whitelisted_methods` in
`sketch.hooks` sends GitHub's callback here instead. The URL stays the same.

Only the question "which account?" is answered here. Frappe still asks GitHub
who this is, refuses an email GitHub has not verified, checks the state, refuses
a disabled account, signs up a new person and picks the page to return to.
"""

import frappe
from frappe.utils.oauth import get_info_via_oauth, login_oauth_user

from sketch.user_hooks import SYSTEM_USERS

PROVIDER = "github"


@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def login_via_github(code: str, state: str) -> None:
	"""Sign in to the account that holds this GitHub id. When none does, Frappe matches by email."""
	info = get_info_via_oauth(PROVIDER, code)
	if user := account_with_github_id(info.get("id")):
		# Frappe finds the User by this value. It writes nothing to a User that already has a GitHub id.
		info["email"] = user
	login_oauth_user(info, provider=PROVIDER, state=state)


def account_with_github_id(github_id: int | str | None) -> str | None:
	"""The User that holds this GitHub account id, or None.

	Before this rule, a changed email could leave two accounts with one id. The
	older one wins, because it is the one the person was invited on. A disabled
	account comes after an enabled one, and is still returned when it is the only
	one: Frappe then refuses it, where None would let the email open another.

	Never Administrator, the same as an email code.
	"""
	if not github_id:
		return None

	login = frappe.qb.DocType("User Social Login")
	user = frappe.qb.DocType("User")
	found = (
		frappe.qb.from_(login)
		.join(user)
		.on(user.name == login.parent)
		.select(user.name)
		.where(login.parenttype == "User")
		.where(login.provider == PROVIDER)
		.where(login.userid == str(github_id))
		.where(user.name.notin(SYSTEM_USERS))
		.orderby(user.enabled, order=frappe.qb.desc)
		.orderby(user.creation)
		.limit(1)
		.run(pluck=True)
	)
	return found[0] if found else None
