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
  and linking a finished temp file to the day's name lets exactly one worker
  write the day's salt, never half of it. The folder is outside `public` and
  `private`, so backups never carry it.

The day is the site's own (System Settings time zone), the same day the reports
count in. At midnight the first request makes a new salt, so a guest seen at
23:59 and again at 00:01 is two visitors, on two days.

Counting may never break or slow a page: with no usable salt (an empty or
unreadable file, a folder that cannot be written) `today` is None, the caller
counts nothing, and the problem is logged once a day.
"""

import os
import re
import secrets

import frappe

FOLDER = "visit_salts"

#: Salts this process has read, by (site, day). A file read per request is cheap,
#: but there is no need for it.
_known: dict = {}

#: (site, day) pairs already logged as having no salt.
_warned: set = set()

SALT = re.compile(r"^[a-f0-9]{32}$")


def today() -> str | None:
	"""The salt for the site's current day, made on the first request of the
	day. None when there is no usable salt: count nothing then."""
	from frappe.utils import nowdate

	day = nowdate()
	key = (frappe.local.site, day)
	if key not in _known:
		found = _read_or_make(day)
		if not found:
			_warn_once(key)
			return None
		_known.clear()
		_known[key] = found
	return _known[key]


def clean() -> None:
	"""Delete every salt but today's. The daily scheduler calls this, so a salt
	lives one day even on a site nobody visits the next day."""
	from frappe.utils import nowdate

	_delete_all_but(nowdate())


def _read_or_make(day: str) -> str | None:
	folder = frappe.get_site_path(FOLDER)
	path = os.path.join(folder, day)
	try:
		if os.path.exists(path):
			return _read(path)
		os.makedirs(folder, exist_ok=True)
		# Written whole under a temp name, then linked to the day's name: of two
		# workers starting the day at once, the first link wins and the other
		# reads it, and nobody ever reads half a salt.
		temp = f"{path}.{secrets.token_hex(4)}.tmp"
		handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
		try:
			with os.fdopen(handle, "w") as file:
				file.write(secrets.token_hex(16))
			os.link(temp, path)
		except FileExistsError:
			return _read(path)
		finally:
			os.remove(temp)
		_delete_all_but(day)
		return _read(path)
	except OSError:
		return None


def _read(path: str) -> str | None:
	with open(path) as file:
		found = file.read().strip()
	return found if SALT.match(found) else None


def _warn_once(key: tuple) -> None:
	if key in _warned:
		return
	_warned.add(key)
	frappe.logger("sketch.events").error(
		f"no usable visit salt in {frappe.get_site_path(FOLDER)} for {key[1]}: visits are not counted"
	)


def _delete_all_but(day: str) -> None:
	folder = frappe.get_site_path(FOLDER)
	if not os.path.isdir(folder):
		return
	for name in os.listdir(folder):
		# Today's temp files belong to a worker that is writing the salt now.
		if name != day and not name.startswith(f"{day}."):
			try:
				os.remove(os.path.join(folder, name))
			except FileNotFoundError:
				pass
			except OSError as error:
				# An old salt that will not go must not cost today's: keep counting, say so once.
				key = (frappe.local.site, day, "delete")
				if key not in _warned:
					_warned.add(key)
					frappe.logger("sketch.events").error(
						f"could not delete the old visit salt {name} in {folder}: {error.strerror}"
					)
