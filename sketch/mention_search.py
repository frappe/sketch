# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Core's @mention search, for Desk users only.

Core gives anyone signed in the names and emails of the site's Desk users, and here anyone can sign up.
"""

import frappe
from frappe.desk import search


@frappe.whitelist()
def get_names_for_mentions(search_term: str, page_length: int = 10) -> list[dict]:
	"""What Desk's own address for the search answers with (`override_whitelisted_methods`)."""
	frappe.only_for("Desk User")
	return search.get_names_for_mentions(search_term, page_length)


def close_core_search() -> None:
	"""A `before_request` hook: core's function takes no request itself, by any name it is imported under.

	The override above is by name, and Frappe calls a function by any module that holds it. What a request may
	call is a set of functions kept by each process, so this runs in every worker, before the request is served. It closes the function for every site
	that process serves, so a bench with Sketch on it serves Sketch sites only.
	"""
	frappe.whitelisted.discard(search.get_names_for_mentions)
