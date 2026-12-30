# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sizes an agent made up by hand (`max-w-[60rem]`, `rounded-[10px]`), each with the step frappe-ui has for it.

`check` reports them, so every screen keeps to one scale. The steps are frappe-ui's own: `tailwind/tokens` for type,
corners and spacing, and Tailwind's names for the wide `max-w-*`.
"""

import re
from bisect import bisect_left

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
# Each scale is in px, smallest first.
TYPE = {11: "2xs", 12: "xs", 13: "sm", 14: "base", 15: "md", 16: "lg", 17: "xl", 18: "2xl"}
CORNERS = {4: "1", 5: "2", 6: "3", 8: "4", 10: "5", 12: "6", 16: "7", 20: "8"}
WIDTHS = {384: "sm", 448: "md", 512: "lg", 576: "xl", 672: "2xl", 768: "3xl", 896: "4xl", 1024: "5xl", 1152: "6xl", 1280: "7xl"}
SMALLEST_CORNER = 3
# A corner this large is a pill, whatever number was written.
PILL_CORNER = 500
# frappe-ui's spacing: halves to 19.5, then every step to 128 (32rem). It is runtime/tailwind/preset-browser.js's scale too.
STEPS = {1: "px"} | {n * 2: f"{n / 2:g}" for n in range(1, 40)} | {n * 4: f"{n}" for n in range(20, 129)}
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

	left = lines[MAX_FILES:]
	if left:
		message = f"{len(left)} more file(s) with sizes made up by hand, not listed: fix these, then check again"
		lines[MAX_FILES:] = [{"route": left[0]["route"], "kind": "custom-size", "message": message}]
	return lines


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
		return TYPE[18] if px > 18 else closest(TYPE, px)

	if utility.startswith("rounded"):
		if px >= PILL_CORNER:
			return "full"
		return closest(CORNERS, px) if px >= SMALLEST_CORNER else None

	if utility == "max-w" and px >= min(WIDTHS):
		return WIDTHS.get(px) or STEPS.get(px) or closest(WIDTHS, px)

	return closest(STEPS, px) if 1 <= px <= FURTHEST else None


def closest(scale: dict[int, str], px: float) -> str | None:
	"""The step nearest to a size, or None when the nearest one would change the look: over 2px and a tenth away."""
	known = list(scale)
	at = bisect_left(known, px)
	near = min(known[max(at - 1, 0) : at + 1], key=lambda step: abs(step - px))
	return scale[near] if abs(near - px) <= 2 or abs(near / px - 1) <= 0.1 else None
