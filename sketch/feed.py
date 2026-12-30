# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The public feed's queries: one batch of public Prototypes, most liked first or newest first.
The organisation screen pages the same way, over what is shared with one domain.

Keyset paging, not offset. The sort key is (`tree_modified`, `creation`,
`name`), all descending, and the cursor is the last row's key. A Prototype
that is published or edited while someone scrolls sorts above the cursor, so
it can never repeat a card further down or push one out of the next batch.

Both indexes the query reads are in the controller's `on_doctype_update`.

Popular (`popular_batch`) lists the same rows in another order and pages by
offset instead. Its order is a count that moves under the reader as people
like things, so no cursor can hold it still: a card that climbs may show
twice, and the screen drops the second (`feed.ts`).

`access` being public is the whole permission check, as it always was here: it is set
in this file and never taken from the caller. A row whose owner has no
username is left out in SQL, because `/u/<username>/<slug>` is the only
address a Prototype has, and a batch filtered after the query would come back
short.
"""

import json

import frappe
from frappe.query_builder import DocType
from frappe.query_builder.functions import Count, Sum
from frappe.utils import get_datetime

from sketch import access, sharing

#: The batch the feed asks for, and the most one call returns.
DEFAULT_LIMIT = 24
MAX_LIMIT = 48

#: A title is a Data field, 140 characters. A longer search matches nothing.
MAX_SEARCH = 140

#: The feed's two orders: `?sort=` on the screen, `sort` on the API.
NEWEST = "newest"
POPULAR = "popular"

#: The organisation screen's two tabs beside All: `?tab=` on the screen, `kind` on the API.
PROTOTYPES = "prototypes"
PAGES = "pages"

Prototype = DocType("Sketch Prototype")
User = DocType("User")


def batch(limit: int, cursor: str, search: str, owner: str) -> tuple[list[dict], str | None]:
	"""One batch of public rows after `cursor`, and the cursor for the next, or None at the end."""
	return _newest(_filtered(_public(), search, owner), limit, cursor)


def organisation_batch(
	domain: str, limit: int, cursor: str, search: str, owner: str, kind: str
) -> tuple[list[dict], str | None]:
	"""One batch of what anyone shared with `domain`, newest first. The caller has checked the reader is in it."""
	query = _filtered(_shared_with(domain), search, owner)
	if kind:
		query = query.where(Prototype.is_page == int(kind == PAGES))
	return _newest(query, limit, cursor)


def organisation_owners(domain: str) -> list[dict]:
	"""Everyone who shared something with `domain`: how many each has, and how many of those are Pages."""
	return _by_owner(_shared_with(domain))


def organisation_count(domain: str) -> int:
	return _shared_with(domain).select(Count(Prototype.name)).run()[0][0]


def _newest(query, limit: int, cursor: str) -> tuple[list[dict], str | None]:
	limit = min(max(int(limit or DEFAULT_LIMIT), 1), MAX_LIMIT)
	query = query.select(
		Prototype.name,
		Prototype.title,
		Prototype.slug,
		Prototype.owner,
		Prototype.creation,
		Prototype.tree_modified,
		Prototype.like_count,
		User.username,
		User.full_name,
		User.user_image,
	)
	if cursor:
		query = query.where(_after(*_parse_cursor(cursor)))

	rows = (
		query.orderby(Prototype.tree_modified, order=frappe.qb.desc)
		.orderby(Prototype.creation, order=frappe.qb.desc)
		.orderby(Prototype.name, order=frappe.qb.desc)
		.limit(limit + 1)
		.run(as_dict=True)
	)
	more = len(rows) > limit
	rows = rows[:limit]
	return rows, (_cursor_of(rows[-1]) if more else None)


def popular_batch(limit: int, cursor: str, search: str, owner: str) -> tuple[list[dict], str | None]:
	"""One batch of public rows, most liked first, and the next offset.

	The order is `like_count`, every like ever, the number each card's heart shows. Every row
	`batch` would list, liked or not, so Popular is empty only when Newest is. Ties go to the
	Newest tab's own order, whose last key, `name`, is unique: one order on every
	read, so an offset never repeats or skips a row while nobody likes anything.
	"""
	limit = min(max(int(limit or DEFAULT_LIMIT), 1), MAX_LIMIT)
	offset = _parse_offset(cursor)
	query = _public().select(
		Prototype.name,
		Prototype.title,
		Prototype.slug,
		Prototype.owner,
		Prototype.creation,
		Prototype.tree_modified,
		Prototype.like_count,
		User.username,
		User.full_name,
		User.user_image,
	)
	rows = (
		_filtered(query, search, owner)
		.orderby(Prototype.like_count, order=frappe.qb.desc)
		.orderby(Prototype.tree_modified, order=frappe.qb.desc)
		.orderby(Prototype.creation, order=frappe.qb.desc)
		.orderby(Prototype.name, order=frappe.qb.desc)
		.limit(limit + 1)
		.offset(offset)
		.run(as_dict=True)
	)
	more = len(rows) > limit
	return rows[:limit], (str(offset + limit) if more else None)


def owners() -> list[dict]:
	"""Everyone with something public, and how many each has: true totals, not a loaded count."""
	return _by_owner(_public())


def _by_owner(query) -> list[dict]:
	"""The owners of `query`'s rows, most first."""
	rows = (
		query.select(
			User.username,
			User.full_name,
			User.user_image,
			Count(Prototype.name).as_("count"),
			Sum(Prototype.is_page).as_("pages"),
		)
		.groupby(User.username, User.full_name, User.user_image)
		.run(as_dict=True)
	)
	return sorted(
		(
			{
				"username": row.username,
				"full_name": row.full_name or row.username,
				"user_image": sharing.photo(row.user_image),
				"count": row.count,
				"pages": int(row.pages or 0),
			}
			for row in rows
		),
		key=lambda one: (-one["count"], one["full_name"]),
	)


def _public():
	return _addressed().where(Prototype.access == access.PUBLIC)


def _shared_with(domain: str):
	return _addressed().where(Prototype.access == access.DOMAIN).where(Prototype.access_domain == domain)


def _addressed():
	"""Prototypes joined to an owner who has a username."""
	return (
		frappe.qb.from_(Prototype)
		.join(User)
		.on(User.name == Prototype.owner)
		.where(User.username.isnotnull())
		.where(User.username != "")
	)


def _filtered(query, search: str, owner: str):
	search = (search or "").strip()
	if len(search) > MAX_SEARCH:
		frappe.throw(frappe._("Search is too long"), frappe.ValidationError)
	if search:
		escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
		query = query.where(Prototype.title.like(f"%{escaped}%"))
	if owner:
		query = query.where(User.username == owner)
	return query


def _after(modified, creation, name):
	"""Rows that sort after the cursor's row, in the feed's descending order."""
	return (Prototype.tree_modified < modified) | (
		(Prototype.tree_modified == modified)
		& ((Prototype.creation < creation) | ((Prototype.creation == creation) & (Prototype.name < name)))
	)


def _cursor_of(row) -> str:
	return json.dumps([str(row.tree_modified), str(row.creation), row.name])


def _parse_offset(cursor: str) -> int:
	"""A Popular cursor: the count of rows already sent, as digits. Anything else is refused."""
	if not cursor:
		return 0
	if not cursor.isdigit():
		frappe.throw(frappe._("Invalid cursor"), frappe.ValidationError)
	return int(cursor)


def _parse_cursor(cursor: str) -> tuple:
	"""The three parts of a cursor this module wrote. Anything else is refused, never guessed at."""
	try:
		modified, creation, name = json.loads(cursor)
		if not all(isinstance(part, str) and part for part in (modified, creation, name)):
			raise ValueError
		return get_datetime(modified), get_datetime(creation), name
	except (ValueError, TypeError):
		frappe.throw(frappe._("Invalid cursor"), frappe.ValidationError)
