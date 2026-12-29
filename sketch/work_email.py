# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Confirming a work email on an account that signs in some other way.

Many people sign in with GitHub under a personal address, so Sketch cannot tell which
organisation they are in. They enter their work email and the 6-digit code sent there
(`sketch.sign_in`). After that the address says where they belong (`sketch.organisation`), and
signing in with it opens the same account.
"""

import frappe
from frappe import _

from sketch import organisation, personal_email, sign_in


class EmailHasAccountError(frappe.ValidationError):
	"""The address signs in to an account of its own. The join page offers that account."""


class RemovedFromOrganisationError(frappe.ValidationError):
	"""An admin removed this person, so the address does not make them a member."""


@frappe.whitelist(methods=["POST"])
def send_code(email: str) -> dict:
	"""Email a code to a work address the signed-in person says is theirs. Returns `{email, resend_in}`."""
	return sign_in.issue_code(_work_address(email), holder=sign_in.signed_in_user())


@frappe.whitelist(methods=["POST"])
def confirm(email: str, code: str) -> dict:
	"""Keep the address once its code comes back. Returns the person's organisation, `{email, domain}`.

	Whether the address is someone else's, or was removed from its organisation, is said only
	here, to a person who has read its inbox. `send_code` answers the same for every address, so
	nobody can use it to learn who is on Sketch.
	"""
	user = sign_in.signed_in_user()
	email = _work_address(email)
	sign_in.use_code(email, code, holder=user)
	if not organisation.confirm(user, email, organisation.CODE):
		frappe.throw(_("That email already has its own Sketch account."), EmailHasAccountError)

	domain = personal_email.domain_of(email)
	# Not the address: a colleague who takes over a leaver's inbox is still a member.
	if organisation.removed_from(domain, user):
		# The refusal must not undo what was just kept: that this address is a removed person's.
		frappe.db.commit()
		frappe.throw(
			_("You were removed from {0}. Ask an admin to add you back.").format(
				organisation.name_of(domain)
			),
			RemovedFromOrganisationError,
		)

	return organisation.of(user)


def _work_address(email: str) -> str:
	value = sign_in.clean_email(email)
	if personal_email.is_personal(value):
		frappe.throw(
			_("Use your work email. A personal address doesn't belong to an organisation."),
			frappe.ValidationError,
		)
	return value
