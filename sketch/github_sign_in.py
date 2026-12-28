# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""GitHub sign-in that knows a person by their GitHub account id, not only by their email.

Frappe looks for the User by email alone, so someone who changes their email on
GitHub got a second, empty account. `override_whitelisted_methods` in
`sketch.hooks` sends GitHub's callback here instead. The URL stays the same.

GitHub also lists every address of the account, each with its own `verified`, under the
`user:email` permission Sketch asks for already. They are read here, so a work address
gives the person their organisation (`sketch.provider_sign_in`).

Frappe still asks GitHub who this is, refuses an email GitHub has not verified, checks
the state, refuses a disabled account, signs up a new person and picks the page to
return to.
"""

import frappe
from frappe.utils import oauth

from sketch import provider_sign_in
from sketch.user_hooks import SYSTEM_USERS

PROVIDER = "github"


@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def login_via_github(code: str, state: str) -> None:
	"""Sign in to the account that holds this GitHub id. When none does, or two do, the email decides."""
	from rauth.utils import parse_utf8_qsl

	answer = {}

	def keep_token(body):
		# The default decoder. Frappe drops the token once it has the profile, and the addresses need it too.
		answer.update(parse_utf8_qsl(body))
		return answer

	info = oauth.get_info_via_oauth(PROVIDER, code, decoder=keep_token)
	provider_sign_in.finish(
		PROVIDER,
		"GitHub",
		info,
		state,
		account=account_with_github_id(info.get("id")),
		others=verified_addresses(answer.get("access_token")),
	)


def account_with_github_id(github_id: int | str | None) -> str | None:
	"""The User that holds this GitHub account id, or None.

	Two accounts may hold one id: before this rule, a changed email made a second one. Then the
	id says nothing about whose it is, so the answer is None and the email GitHub has verified
	decides. When every account that holds it is disabled, one is returned: Frappe then refuses
	it, where None would let the email open another.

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
		.select(user.name, user.enabled)
		.distinct()
		.where(login.parenttype == "User")
		.where(login.provider == PROVIDER)
		.where(login.userid == str(github_id))
		.where(user.name.notin(SYSTEM_USERS))
		.run(as_dict=True)
	)
	if len(found) > 1 and any(holder.enabled for holder in found):
		return None
	return found[0].name if found else None


def verified_addresses(token: str | None) -> list[str]:
	"""Every address GitHub has verified for this person. Empty when GitHub does not answer: sign-in goes on."""
	try:
		session = oauth.get_oauth2_flow(PROVIDER).get_session(token)
		rows = session.get("/user/emails", params={"per_page": 100}).json()
		return [row["email"].lower() for row in rows if row.get("verified") is True]
	except Exception:
		frappe.logger("sketch").error("could not read GitHub's email addresses", exc_info=True)
		return []
