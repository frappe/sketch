# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""GitHub sign-in: which account it opens, and which addresses it names.

Frappe looks for the User by `User.email` alone, so someone who changes their email on
GitHub got a second, empty account. `override_whitelisted_methods` in `sketch.hooks` sends
GitHub's callback here instead, to do what Frappe does not. The URL stays the same.

- A callback counts only in the browser that left for GitHub (`sketch.github_link`). Any other goes
  to /login, before GitHub is asked anything.
- The GitHub account id finds the account first, whatever its email is now.
- Else the account whose login is GitHub's primary email, when that is a personal address. GitHub
  verified the address once and never asks again, so whoever has a work address there may have lost
  the mailbox to that account's owner. They prove it with a code first (`needs_code`,
  `sketch.github_link`).
- Never the account that confirmed it as a work email (`sketch.work_email`), for the same reason.
- GitHub lists every address of the account, each with its own `verified`, under the
  `user:email` permission Sketch asks for already. The verified ones are kept
  (`sketch.organisation`). A work address among them makes nobody a member:
  the work email field starts with it, and a code to it does the rest.

An address GitHub does not mark verified is never used, and one that is not plain
(`organisation.is_plain`) never reaches Frappe, which finds the User by it.

Frappe still asks GitHub who this is, refuses an email GitHub has not verified, checks
the state, refuses a disabled account, signs up a new person and picks the page to
return to.
"""

import frappe
from frappe import _
from frappe.utils import oauth

from sketch import github_link, organisation, personal_email
from sketch.github_link import PROVIDER
from sketch.user_hooks import SYSTEM_USERS

LOGIN_PATH = "/login"
#: /login for somebody whose way through GitHub came to nothing. The page says so (`sketch/www/login.py`).
REFUSED_PATH = f"{LOGIN_PATH}?github=refused"


@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def login_via_github(code: str = "", state: str = "") -> None:
	"""Sign in to the account that holds this GitHub id. When none does, or two do, the email decides.

	There is no `code` when the person pressed Cancel at GitHub.
	"""
	from rauth.utils import parse_utf8_qsl

	if not github_link.started_here(state) or not code:
		return go_to(REFUSED_PATH)

	answer = {}

	def keep_token(body):
		# The default decoder. Frappe drops the token once it has the profile, and the addresses need it too.
		answer.update(parse_utf8_qsl(body))
		return answer

	info = oauth.get_info_via_oauth(PROVIDER, code, decoder=keep_token)
	finish(
		info,
		state,
		account=account_with_github_id(info.get("id")),
		others=verified_addresses(answer.get("access_token")),
	)


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])  # nosemgrep: guest-whitelisted-method
def custom(code: str = "", state: str = "") -> None:
	"""Core's callback for a provider the site added itself. It takes GitHub too, and must not skip `finish`."""
	from frappe.integrations import oauth2_logins

	# As core reads it: /api/method/<this method>/<provider>
	provider = frappe.request.path.rstrip("/").rpartition("/")[2]
	# Asked of the database, which reads "GitHub" and "github " as "github" too.
	if frappe.db.get_value("Social Login Key", provider, "name") == PROVIDER:
		return login_via_github(code, state)
	return oauth2_logins.custom(code, state)


def finish(info: dict, state: str, account: str | None = None, others: list[str] | None = None) -> None:
	"""Sign in with Frappe, then keep the addresses GitHub has verified.

	`account` is the User the GitHub id already names, and beats any address.
	`others` are verified addresses besides `info["email"]`.
	The caller knows that this browser left for GitHub with `state`.

	Somebody new gets an account without a code, a work address included. So a person who has left a
	company can still make one whose login is their old address. A colleague who is given that mailbox
	later, and signs in with a code before anybody confirmed the address, lands in that account. We
	accept that for now.
	"""
	email = (info.get("email") or "").lower()
	named_by_id = bool(account)
	verified = []
	if email and info.get("email_verified") is True:
		verified = [email, *(one for one in others or [] if one != email)]
		account = account or organisation.account_with(email)
	if account in SYSTEM_USERS or (email and not account and not organisation.is_plain(email)):
		frappe.throw(_("This account can't sign in here."), frappe.PermissionError)

	if not named_by_id and needs_code(email, info.get("id")):
		return ask_for_code(email, info, state)

	# Frappe finds the User by this value. An account's id is no email any more in a newer Frappe.
	login = frappe.db.get_value("User", account, "email") if account else email
	oauth.login_oauth_user({**info, "email": login}, provider=PROVIDER, state=state)

	# Somebody new has an account only now.
	account = account or organisation.account_with(email)
	# Frappe refuses a stale or forged `state` and signs nobody in. The session may then be somebody
	# else's, who must not be given these addresses.
	if not account or frappe.session.user != account:
		return

	for one in verified:
		organisation.confirm(account, one, organisation.GITHUB)
	# The callback is a GET, which Frappe does not commit.
	frappe.db.commit()


def needs_code(email: str, github_id: int | str | None) -> bool:
	"""Is GitHub's word too little to open the account whose login is `email`?

	For a work address, unless the account holds this GitHub id: two accounts may, and then the id
	alone named neither.
	"""
	account = organisation.account_with(email)
	if not account or personal_email.is_personal(email):
		return False
	return not (github_id and github_link.is_held(github_id, account))


def ask_for_code(email: str, info: dict, state: str) -> None:
	"""Go to /login, which emails a code to `email` as if they had typed it there. Nobody is signed in yet."""
	if oauth.consume_oauth_state(state) is None:
		return go_to(REFUSED_PATH)

	github_link.hold(email, info)
	go_to(LOGIN_PATH)


def go_to(path: str) -> None:
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = path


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
