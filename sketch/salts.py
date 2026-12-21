# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The salt of the day that guest visitor ids are hashed with (`sketch.visits`).

One random salt per site per day, the way Plausible keeps theirs: yesterday's is
deleted, so a stored id can no longer be tied back to an address and a browser.

It lives in a file in the site's folder (`sites/<site>/visit_salts/<date>`),
not in the database and not in the cache:

- Not the database: a page load is a GET, which Frappe rolls back, so writing
  the salt there means committing someone else's half-done work. The site's
  database backups would also keep every salt it ever had.
- Not the cache: Redis is emptied on a restart, and a new salt mid-day counts
  every guest of that day twice.
- A file survives restarts, every worker of the bench reads the same folder,
  and creating it with O_EXCL lets exactly one worker write the day's salt. The
  folder is outside `public` and `private`, so backups never carry it.

The day is the site's own (System Settings time zone), the same day the reports
count in. At midnight the first request makes a new salt, so a guest seen at
23:59 and again at 00:01 is two visitors, on two days.
"""

import os
import secrets
import time

import frappe

FOLDER = "visit_salts"

#: Salts this process has read, by (site, day). A file read per request is cheap,
#: but there is no need for it.
_known: dict = {}


def today() -> str:
	"""The salt for the site's current day, made on the first request of the day."""
	from frappe.utils import nowdate

	day = nowdate()
	key = (frappe.local.site, day)
	if key not in _known:
		_known.clear()
		_known[key] = _read_or_make(day)
	return _known[key]


def clean() -> None:
	"""Delete every salt but today's. The daily scheduler calls this, so a salt
	lives one day even on a site nobody visits the next day."""
	from frappe.utils import nowdate

	_delete_all_but(nowdate())


def _read_or_make(day: str) -> str:
	folder = frappe.get_site_path(FOLDER)
	os.makedirs(folder, exist_ok=True)
	path = os.path.join(folder, day)
	try:
		# O_EXCL: of two workers starting the day at once, one writes and the
		# other reads what it wrote.
		handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
	except FileExistsError:
		return _read(path)
	with os.fdopen(handle, "w") as file:
		file.write(secrets.token_hex(16))
	_delete_all_but(day)
	return _read(path)


def _read(path: str) -> str:
	# The writer may not have finished: wait for the 32 characters.
	for _ in range(50):
		with open(path) as file:
			found = file.read().strip()
		if len(found) == 32:
			return found
		time.sleep(0.01)
	raise RuntimeError(f"the visit salt at {path} is incomplete")


def _delete_all_but(day: str) -> None:
	folder = frappe.get_site_path(FOLDER)
	if not os.path.isdir(folder):
		return
	for name in os.listdir(folder):
		if name != day:
			try:
				os.remove(os.path.join(folder, name))
			except FileNotFoundError:
				pass
