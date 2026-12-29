"""Sketch's own /login.

`TemplatePage.set_template_path` walks `reversed(frappe.get_active_apps())`
(`frappe/website/page_renderers/template_page.py:51`), so `sketch/www/login.html`
is found before `frappe/www/login.html`, and `set_pymodule` then picks up this
module beside it (`template_page.py:129-145`).

The login decision stays in core. This module borrows core's context, so the
OAuth URLs and the redirect for a visitor who is already signed in are core's,
unchanged. Sketch sends no `redirect-to` to this page: core resolves that value
against the request host, which the tunnel rewrites. `sketch/www/sketch.py`
carries the wanted path in a cookie instead.
"""

import re
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.www.login import get_context as get_core_context

from sketch import github_link, github_sign_in, join, organisation, prototype, sharing
from sketch.www.sketch import AFTER_LOGIN_COOKIE

no_cache = True


def get_context(context):
	"""Core's login context, with the two dead surfaces removed.

	`signup_form_template` is a rendered email and password form
	(`frappe/templates/signup.html`). Sketch signs people in with an email code
	or GitHub, never a password, so that form is never offered:
	`disable_user_pass_login` is 1 once the GitHub key is enabled
	(`sketch/install.py`, `disable_email_login`). Dropping it here means no
	template can print it by accident.

	The other one is `disable_signup`. It is 1, and core's template answers the
	flag with a "Signups have been disabled for this website." block
	(`frappe/www/login.html:144-146`). The sentence is false on this site: the
	GitHub Social Login Key carries `sign_ups = "Allow"`, and
	`provider_allows_signup` reads the key before it reads Website Settings
	(`frappe/utils/oauth.py`), so the GitHub button does create accounts. The
	Sketch template renders no signup section at all, which is why the flag is
	left exactly as core computed it: nothing reads it (problem 8.2).

	`title` is sentence case, like every other header in Sketch (problem 8.3).
	`Website Settings.title_prefix` turns it into "Sketch - Sign in"
	(`frappe/website/page_renderers/base_template_page.py:43`).
	"""
	from sketch import visits

	visits.track("login")
	get_core_context(context)

	context.title = "Sign in"
	context.signup_form_template = None
	context.reason = reason()
	# A join link sent them, so the page says where they are going and which address gets them in.
	context.join_domain = join.domain_in(_after_login())
	context.join_name = organisation.name_of(context.join_domain) if context.join_domain else ""
	# GitHub named the work address of an account: the page asks for a code to it at once.
	context.code_address = github_link.address_once()
	# Core's own words, for a sign-in that another browser started or that took too long.
	context.github_problem = (
		_("Your login attempt is invalid or has expired. Please try again.")
		if frappe.form_dict.get("github") == "refused"
		else ""
	)
	# GitHub only: its callback is the one that checks the address (`sketch/github_sign_in.py`).
	context.provider_logins = [
		one for one in context.provider_logins if one["name"] == github_sign_in.PROVIDER
	]

	return context


COMMENTING = re.compile(r"^/u/([^/?#]+)/([^/?#]+)\?(?:[^#]*&)?commenting=1(?:&|#|$)")


def reason() -> str:
	"""Why this visitor is here, when a Prototype's "Sign in to comment" sent them.

	The path to come back to rides in a cookie (sketch/www/sketch.py). Only a
	Prototype this visitor can open is named: they are not learning a title they
	could not already read.
	"""
	found = COMMENTING.match(_after_login())
	doc = prototype.resolve_public(*found.groups()) if found else None
	if not doc or not sharing.can_view(doc.name, frappe.session.user):
		return ""
	return f"Sign in to comment on {doc.title}"


def _after_login() -> str:
	return unquote(frappe.request.cookies.get(AFTER_LOGIN_COOKIE) or "")
