# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Mark every card picture stale, once, so each is taken again of `/`.

Cards captured before the card took `/` (PR #90) show whichever static route
the router listed first, and Refresh preview, the way to fix one by hand, is
gone. A stale card keeps its picture and is captured again in the background
on its owner's next gallery read, within the per-account throttle
(`thumbnails.CAPTURES_PER_ACCOUNT`). So this patch only rewrites sidecars: no
browser runs here.
"""

import json
import os

import frappe

from sketch import thumbnails


def execute():
	root = frappe.get_site_path(*thumbnails.ROOT)
	if not os.path.isdir(root):
		return

	for name in os.listdir(root):
		path = os.path.join(root, name, thumbnails.META)
		stored = thumbnails.meta(name)
		if not stored.get("rev"):
			continue

		# No tree has this revision, so `thumbnails.state` reads "stale". The
		# stamp stays, so the URL and the browser's cached copy stay too.
		stored["rev"] = "before-landing-page"
		with open(path, "w", encoding="utf-8") as handle:
			json.dump(stored, handle)
