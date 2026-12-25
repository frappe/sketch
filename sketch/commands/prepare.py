# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""`bench --site <site> sketch-prepare <username>/<slug>`: make Prototypes open faster (`sketch/prepared.py`)."""

import sys
import time

import click
import frappe
from frappe.commands import get_site, pass_context

from sketch import prepared, prototype


@click.command("sketch-prepare")
@click.argument("prototypes", nargs=-1, metavar="[USERNAME/SLUG]...")
@click.option("--recent", type=click.IntRange(min=1), help="Also the N Prototypes people opened most lately.")
@click.option("--forget", is_flag=True, help="Delete what was prepared for them instead.")
@pass_context
def sketch_prepare(context, prototypes, recent, forget):
	"""Prepare Prototypes, one at a time, so their links open faster."""
	if not prototypes and not recent:
		raise click.UsageError("Name a Prototype as username/slug, or pass --recent N.")

	site = get_site(context)
	frappe.init(site=site)
	frappe.connect()
	try:
		failed = run(prototypes, recent, forget)
	finally:
		frappe.destroy()
	if failed:
		sys.exit(1)


def run(prototypes, recent: int | None, forget: bool) -> int:
	"""Do each one and say how it went. Returns how many did not work."""
	todo = {address: named(address) for address in prototypes}
	for name in prepared.recent(recent) if recent else []:
		if name not in todo.values():
			todo[address_of(name)] = name

	failed = 0
	for address, name in todo.items():
		done, said = one(name, forget)
		failed += not done
		click.echo(f"{address:<48} {said}")

	if not forget and not prepared.is_on():
		click.echo(
			'Prepared pages are off on this site. Set "prepared_pages": 1 in its config to serve them.'
		)
	return failed


def one(name: str | None, forget: bool) -> tuple[bool, str]:
	"""(whether it worked, what to print)."""
	if not name:
		return False, "not found"
	if forget:
		prepared.forget(name)
		return True, "forgotten"

	started = time.monotonic()
	try:
		size = prepared.prepare(name)
	except prepared.NotPrepared as why:
		return False, f"not prepared: {why}"
	except Exception as error:
		# The next one may still work.
		frappe.logger("sketch.prepared").error(f"could not prepare {name}", exc_info=True)
		return False, f"not prepared: {error!r}"
	return True, f"done in {time.monotonic() - started:.1f} s, {size / 1000:.0f} KB"


def named(address: str) -> str | None:
	"""The Prototype at <username>/<slug>, private ones too: whoever runs a command has the whole site."""
	username, _, slug = address.strip("/").removeprefix("u/").partition("/")
	doc = prototype.resolve_public(username, slug)
	return doc and doc.name


def address_of(name: str) -> str:
	owner, slug = frappe.db.get_value("Sketch Prototype", name, ["owner", "slug"])
	return f"{frappe.db.get_value('User', owner, 'username')}/{slug}"


commands = [sketch_prepare]
