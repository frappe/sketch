# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Tell the agent at once when it wrote a setting frappe-ui ignores.

`<Dropdown placement="bottom-end">` compiles, renders and does nothing: Vue
drops a setting nobody declared, and the menu opens in the wrong place. So the
reply to a write names every such setting in the files it touched, and every
required one that is missing.

What each component takes comes from `frappe_ui_settings/<version>.json`, one
list per Runtime, which `runtime/settings-list/make.mjs` reads off frappe-ui
itself. A component the list calls `open` is never flagged, and neither is
anything an element could take: silence beats a wrong message.

The check never breaks a write. Any failure is logged and the reply stays as it
was. Set `ignored_settings_check` to 0 in the site config to turn it off.
"""

import difflib
import json
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

import frappe
from frappe.utils import cint

from sketch import events, prototype_files
from sketch.vue_tags import Tag, VueFile

SETTINGS_DIR = os.path.join(os.path.dirname(__file__), "frappe_ui_settings")

MAX_LINES = 10
MAX_PLACES = 5
MAX_NAMES = 8

#: The most text one write has read. Real writes stay far below: this bounds
#: the time a hostile one can take from a worker.
MAX_CHARS = 2_000_000

#: The most rows one write records, so it cannot fill the request's event buffer.
MAX_EVENTS = 20

#: What replaces a setting agents often reach for: (component, setting) to the
#: settings the advice names, and the advice. It is only given when that
#: version's list has every one of them.
ALIGN_AND_SIDE = 'Use `align` ("start", "center" or "end") and `side`.'
ADVICE = {
	("Dropdown", "placement"): (("Dropdown.align", "Dropdown.side"), ALIGN_AND_SIDE),
	("Popover", "placement"): (("Popover.align", "Popover.side"), ALIGN_AND_SIDE),
	("Tooltip", "placement"): (("Tooltip.side",), "Use `side`."),
	("TabButtons", "buttons"): (("TabButtons.options",), "Use `options`."),
	("List", "rowKey"): (("ListRow.value",), "Put `value` on each ListRow."),
	("ListRow", "item"): (("ListRow.value",), "Use `value`, the row's own id."),
	("Divider", "label"): ((), "Put the text between two Dividers."),
	("Rating", "ratingFrom"): (("Rating.max",), "Use `max`."),
	("SettingsRow", "label"): (("SettingsRow.title",), "Use `title`."),
	("SettingsNavItem", "label"): ((), "Put the text inside the tag."),
	("SettingsNavItem", "icon"): ((), "Put the icon in its `#prefix` slot."),
	("SidebarLabel", "label"): ((), "Put the text inside the tag."),
}

#: How alike two names must be to suggest one for the other, from 0 to 1. Lower,
#: and `label` suggests `labelFor`, which is something else.
CLOSE = 0.8

#: Vue's own, or allowed on every component.
VUE_NAMES = frozenset(("class", "style", "key", "ref", "is", "slot"))

#: Attributes of an HTML element, and properties Vue sets on one. A component
#: may hand them to its element, where they work. `label` and `size` are left
#: out: frappe-ui uses them as settings, and the lists know where they land.
HTML_NAMES = frozenset(
	"""
	abbr accept acceptcharset accesskey action align allow allowfullscreen alt as async autocapitalize
	autocomplete autocorrect autofocus autoplay blocking capture charset checked cite classname color cols
	colspan command commandfor content contenteditable controls coords crossorigin data datetime decoding default defer dir dirname
	disabled download draggable enctype enterkeyhint exportparts fetchpriority for form formaction
	formenctype formmethod formnovalidate formtarget headers height hidden high href hreflang htmlfor
	httpequiv id imagesizes imagesrcset inert innerhtml innertext inputmode integrity ismap itemid itemprop
	itemref itemscope itemtype kind lang list loading loop low max maxlength media method min minlength
	multiple muted name nomodule nonce novalidate open optimum part pattern ping placeholder playsinline
	popover popovertarget popovertargetaction poster preload readonly referrerpolicy rel required reversed
	role rows rowspan sandbox scope scrollleft scrolltop selected shape sizes span spellcheck src srcdoc
	srclang srcset start step tabindex target textcontent title translate type usemap value
	webkitdirectory width wrap writingsuggestions
	""".split()
)

SETTING_NAME = re.compile(r"[A-Za-z][\w-]{0,39}")
#: `[state="late"]`: the file's own styles or script look for it, so it works as a plain attribute.
SELECTED = re.compile(r"\[([\w-]{1,40})(?:[~|^$*]?=|\])")
FREE_NAME = re.compile(r"on|aria-|aria[A-Z]|data-")


@dataclass
class Setting:
	"""One setting as an agent wrote it on a tag."""

	name: str
	written: str
	line: int
	is_model: bool = False
	#: The tag also gives what the advice would name, so this one only has to go.
	is_replaced: bool = False


@dataclass
class Finding:
	"""One component and setting in one file, at every line it is on."""

	path: str
	component: str
	setting: Setting
	missing: bool
	lines: list[int] = field(default_factory=list)

	@property
	def event(self) -> str:
		return f"{self.component}.{self.setting.written if self.setting.is_model else self.setting.name}"


def note(doc, paths: list[str]) -> str:
	"""What to add to the reply of a write: empty when there is nothing to say."""
	try:
		if not cint(frappe.conf.get("ignored_settings_check", 1)):
			return ""

		known = settings_of(doc.pin)
		findings = [
			finding for path, source in _written(doc.name, paths) for finding in check(path, source, known)
		]
		if not findings:
			return ""

		for detail in list(dict.fromkeys(finding.event for finding in findings))[:MAX_EVENTS]:
			events.record(events.IGNORED_SETTING, prototype=doc.name, detail=detail)
		return "\n" + report(findings, doc.pin, known)
	except Exception:
		frappe.logger("sketch.ignored_settings").error(
			"could not check the settings of a write", exc_info=True
		)
		return ""


@lru_cache(maxsize=16)
def settings_of(version: str) -> dict:
	"""{module: {component: what it takes}} for one frappe-ui version, or {} without a list."""
	path = os.path.join(SETTINGS_DIR, f"{os.path.basename(version)}.json")
	if not os.path.isfile(path):
		return {}
	with open(path, encoding="utf-8") as handle:
		return json.load(handle)


def _written(name: str, paths: list[str]) -> Iterator[tuple[str, str]]:
	"""The finished `.vue` files, as they are on disk."""
	left = MAX_CHARS
	for path in dict.fromkeys(paths):
		if not path.endswith(".vue"):
			continue
		with open(prototype_files.safe_join(name, path), encoding="utf-8") as handle:
			source = handle.read()
		left -= len(source)
		if left < 0:
			return
		yield path, source


# --- finding them ------------------------------------------------------------


def check(path: str, source: str, known: dict) -> list[Finding]:
	"""Every ignored or missing setting in one file, by the line it is first on."""
	file = VueFile(source)
	selected = set(SELECTED.findall(source))
	components = {
		tag: (exported, known[module][exported])
		for local, (module, exported) in file.imports.items()
		if exported in known.get(module, {})
		for tag in _spellings(local)
	}
	found: dict[tuple, Finding] = {}
	line_of = _line_counter(source)
	for tag in file.tags(set(components)):
		component, takes = components[tag.name]
		if takes.get("open") or any(re.search("[\"'<]", name) for name, _ in tag.attributes):
			continue
		for setting, missing in _faults(tag, component, takes, line_of):
			if setting.written in selected:
				continue
			key = (component, setting.name, setting.is_model, setting.is_replaced, missing)
			found.setdefault(key, Finding(path, component, setting, missing)).lines.append(setting.line)
	return sorted(found.values(), key=lambda finding: finding.lines[0])


def _spellings(local: str) -> list[str]:
	"""The tags Vue draws an import with: `ListRow`, and `list-row`."""
	kebab = re.sub(r"(?<!^)([A-Z])", r"-\1", local).lower()
	# `<button>` is the element, whatever the file imports.
	return [local, kebab] if "-" in kebab else [local]


def _line_counter(source: str):
	"""Line numbers for positions that only go up, reading the file once."""
	line, counted = 1, 0

	def line_of(position: int) -> int:
		nonlocal line, counted
		if position > counted:
			line, counted = line + source.count("\n", counted, position), position
		return line

	return line_of


def _faults(tag: Tag, component: str, takes: dict, line_of) -> Iterator[tuple[Setting, bool]]:
	"""(setting, whether it is missing) for one tag."""
	first_line = line_of(tag.position)
	given, ignored, spread = set(), [], False
	for name, position in tag.attributes:
		setting = _setting(name)
		if setting is None:
			spread = spread or _hides_names(name)
			continue
		given.add(setting.name)
		if _is_ignored(setting, takes):
			setting.line = line_of(position)
			ignored.append(setting)

	advised = set()
	for setting in ignored:
		instead = _instead(component, setting.name)
		setting.is_replaced = bool(instead) and instead <= given
		advised |= instead
		yield setting, False

	if not spread:
		for name in takes["required"]:
			# The line above already says to use it.
			if name not in given and name not in advised:
				yield Setting(name, name, first_line), True


def _instead(component: str, setting: str) -> set[str]:
	"""The settings of the same component that the advice names, if it has any."""
	needs, _ = ADVICE.get((component, setting), ((), ""))
	return {name for owner, _, name in (need.partition(".") for need in needs) if owner == component}


def _setting(attribute: str) -> Setting | None:
	"""The setting an attribute gives, or None when it gives none we can name."""
	if attribute.startswith("v-model"):
		argument = attribute.removeprefix("v-model").split(".")[0].removeprefix(":")
		if argument and not SETTING_NAME.fullmatch(argument):
			return None
		written = f"v-model:{argument}" if argument else "v-model"
		return Setting(_camel(argument) or "modelValue", written, 0, is_model=True)

	bound = attribute.removeprefix("v-bind") if attribute.startswith("v-bind:") else attribute
	name, _, modifiers = bound.removeprefix(":").partition(".")
	# `.prop` and `.attr` set it on the element, past the component.
	if modifiers and modifiers != "camel":
		return None
	return (
		Setting(_camel(name), name, 0) if SETTING_NAME.fullmatch(name) and not name.startswith("v-") else None
	)


def _hides_names(attribute: str) -> bool:
	"""True for `v-bind="object"` and `:[name]`: it can give any setting."""
	return attribute in ("v-bind", ":") or attribute.startswith(
		(":[", "v-bind:[", "v-model:[", ".", "v-bind.")
	)


def _is_ignored(setting: Setting, takes: dict) -> bool:
	if setting.name in takes["props"] or setting.name in takes["passes"]:
		return False
	# An element never sends a `v-model:open` back, so its attributes excuse none.
	if setting.is_model:
		return True
	return not (
		setting.name in VUE_NAMES or setting.name.lower() in HTML_NAMES or FREE_NAME.match(setting.written)
	)


def _camel(name: str) -> str:
	return re.sub(r"-(\w)", lambda found: found.group(1).upper(), name)


# --- saying it ---------------------------------------------------------------


def report(findings: list[Finding], version: str, known: dict) -> str:
	"""The lines the agent reads: what is wrong, where, and what to write instead."""
	shown = [_line(finding, known) for finding in findings[:MAX_LINES]]
	if len(findings) > MAX_LINES:
		shown.append(f"and {len(findings) - MAX_LINES} more")
	return "\n".join([_heading(findings, version), *shown])


def _heading(findings: list[Finding], version: str) -> str:
	ignored = sum(len(finding.lines) for finding in findings if not finding.missing)
	if ignored == 1:
		return f"frappe-ui {version} ignores 1 setting here, so it changes nothing on the page. Fix it now:"
	if ignored:
		return f"frappe-ui {version} ignores {ignored} settings here, so they change nothing on the page. Fix them now:"

	missing = sum(len(finding.lines) for finding in findings)
	if missing == 1:
		return f"frappe-ui {version} needs 1 setting that is missing here. Add it now:"
	return f"frappe-ui {version} needs {missing} settings that are missing here. Add them now:"


def _line(finding: Finding, known: dict) -> str:
	lines = list(dict.fromkeys(finding.lines))
	places = ", ".join(map(str, lines[:MAX_PLACES]))
	if len(lines) > MAX_PLACES:
		places += f" and {len(lines) - MAX_PLACES} more"
	where = f"{finding.path}:{places}: {finding.component}"
	if finding.missing:
		return f"{where} needs `{finding.setting.name}`."
	return f"{where} ignores `{finding.setting.written}`. {_advice(finding, known)}"


def _advice(finding: Finding, known: dict) -> str:
	if finding.setting.is_replaced:
		return "Remove it."

	components = {name: takes for module in known.values() for name, takes in module.items()}
	needs, text = ADVICE.get((finding.component, finding.setting.name), ((), ""))
	if text and all(_has(components, need) for need in needs):
		return text

	props = components[finding.component]["props"]
	if not props:
		return "It takes no settings."
	by_lower = {name.lower(): name for name in props}
	if close := difflib.get_close_matches(finding.setting.name.lower(), by_lower, n=1, cutoff=CLOSE):
		return f"Did you mean `{by_lower[close[0]]}`?"

	names = ", ".join(f"`{name}`" for name in props[:MAX_NAMES])
	return (
		f"It takes {names} and {len(props) - MAX_NAMES} more."
		if len(props) > MAX_NAMES
		else f"It takes {names}."
	)


def _has(components: dict, need: str) -> bool:
	component, _, setting = need.partition(".")
	return setting in components.get(component, {}).get("props", ())
