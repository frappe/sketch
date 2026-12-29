# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sizes an agent made up by hand (`max-w-[60rem]`, `rounded-[10px]`), each with the step frappe-ui has for it.

`check` reports them, so every screen keeps to one scale. The steps are frappe-ui's own: `tailwind/tokens` for type,
corners and spacing, and Tailwind's names for the wide `max-w-*`.
"""

import re

MAX_FILES = 3
MAX_NAMED = 4
# It reads whole files an agent wrote, so it must stay linear: a match starts only where a class does (never inside a
# run of variants, `a:a:a:`), and a number has one way to match.
SIZE = re.compile(
	r"(?:(?<![\w-])(?<![\w-]:)|(?=!))"
	r"(?P<variants>(?:[\w-]+:)*)!?(?<![\w-])"
	r"(?P<utility>text|rounded(?:-[a-z]{1,2})?|(?:min|max)-[wh]|[wh]|size|gap(?:-[xy])?|space-[xy]|[pm][xytbse]?)"
	r"-\[(?P<number>\d+(?:\.\d+)?|\.\d+)(?P<unit>px|rem)\]"
)
TYPE = {11: "2xs", 12: "xs", 13: "sm", 14: "base", 15: "md", 16: "lg", 17: "xl", 18: "2xl"}
CORNERS = {4: "1", 5: "2", 6: "3", 8: "4", 10: "5", 12: "6", 16: "7", 20: "8"}
WIDTHS = {24: "sm", 28: "md", 32: "lg", 36: "xl", 42: "2xl", 48: "3xl", 56: "4xl", 64: "5xl", 72: "6xl", 80: "7xl"}
SMALLEST_CORNER = 3
# frappe-ui's spacing: halves to 19.5, then every step to 128 (32rem). It is runtime/tailwind/preset-browser.js's scale too.
STEPS = [n / 2 for n in range(1, 40)] + list(range(20, 129))
FURTHEST = 512


def looks(tree: dict[str, str]) -> list[dict]:
	"""One line per file that has any, for the report's `looks`."""
	lines = []
	for path, source in sorted(tree.items()):
		if not path.endswith(".vue"):
			continue

		swaps = dict(filter(None, map(swap, SIZE.finditer(source))))
		if swaps:
			named = ", ".join(f"`{old}` is `{new}`" for old, new in list(swaps.items())[:MAX_NAMED])
			message = f"{len(swaps)} sizes made up by hand, where frappe-ui has its own: {named}"
			lines.append({"route": path, "kind": "custom-size", "message": message})

	return lines[:MAX_FILES]


def swap(match: re.Match) -> tuple[str, str] | None:
	"""The size as written and the step to use, or None when no step is near or a phone needs the size as it is."""
	utility = match["utility"]
	px = float(match["number"]) * (16 if match["unit"] == "rem" else 1)
	# iOS zooms into a field under 16px, so a phone's inputs name that size.
	if utility == "text" and "max-" in match["variants"]:
		return None

	step = nearest(utility, px)
	return (match[0], f"{utility}-{step}") if step else None


def nearest(utility: str, px: float) -> str | None:
	if utility == "text":
		return closest(TYPE, px)

	if utility.startswith("rounded"):
		return closest(CORNERS, px) if px >= SMALLEST_CORNER else None

	if utility == "max-w" and px / 16 >= min(WIDTHS):
		return closest(WIDTHS, px / 16)

	if not 0 < px <= FURTHEST:
		return None

	return f"{min(STEPS, key=lambda step: abs(step * 4 - px)):g}"


def closest(scale: dict[int, str], size: float) -> str:
	return scale[min(scale, key=lambda known: abs(known - size))]
