# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The four levels of who can open a Prototype, and how a Prototype moves between them.

- `invited`: the owner and the people invited. Every Prototype starts here.
- `domain`: also anyone signed in with a confirmed email at `access_domain`.
- `link`: also anyone who has the address with its secret, `link_key` (`sketch.share_link`).
- `public`: anyone, and it is listed.

`Sketch Prototype.access` is the one place the level is kept. What each level lets a
person do is one rule, `sketch.sharing.can_view` and `can_take`. This module only keeps
the three fields right on every save, whoever sends it: the app, MCP, REST or Desk.
"""

import frappe
from frappe import _

from sketch import organisation, share_link

INVITED = "invited"
DOMAIN = "domain"
LINK = "link"
PUBLIC = "public"

LEVELS = (INVITED, DOMAIN, LINK, PUBLIC)

#: What a list has to read for each row, so its address and its badge are right (`sketch.prototype.address`).
FIELDS = ("access", "access_domain", "link_key")


def settle(doc) -> None:
	"""Make `doc`'s level true before it is saved.

	The domain and the secret are the server's to set. They are set on entering a level and
	kept while it stays, so a later change of the owner's email never changes the audience,
	and leaving the link level ends that link for good.
	"""
	before = doc.get_doc_before_save()
	was = before.access if before else None
	doc.access = doc.access or INVITED
	if doc.access not in LEVELS:
		frappe.throw(_("Unknown access level"), frappe.ValidationError)

	stays = doc.access == was
	doc.access_domain = doc.link_key = None
	if doc.access == DOMAIN:
		doc.access_domain = before.access_domain if stays else _domain_of_owner(doc.owner)
	elif doc.access == LINK:
		doc.link_key = before.link_key if stays else share_link.new_key()


def opened_up(doc) -> bool:
	"""Whether this save of `doc` lets in anyone who could not open it before.

	A level is not a wider circle around the one before it: a colleague has no link, and somebody
	with a link may be no colleague. So every change does, except from `public` and to `invited`.
	"""
	before = doc.get_doc_before_save()
	was = before.access if before else None
	return doc.access not in (was, INVITED) and was != PUBLIC


def set_level(doc, level: str) -> None:
	"""Move `doc` to `level`. The caller has checked that the session user owns it."""
	doc.access = level
	doc.save()


def _domain_of_owner(owner: str) -> str:
	found = organisation.of(owner)
	if not found:
		frappe.throw(_("Add your work email first."), frappe.ValidationError)
	return found["domain"]
