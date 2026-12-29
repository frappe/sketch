# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The files a Prototype's page is drawn from, for a visitor who may open it and not read its source.

The browser compiles the page (`runtime/viewer/boot.js`), so whoever opens a Prototype gets the code
it is drawn from. Someone in through a link may not take the source (`sharing.can_take`), so they get
that much and nothing else: no notes, no README, no module nothing names.
"""

import posixpath
import re

from sketch import sharing

#: What `boot.js` reads by name.
ROOTS = ("src/router.ts", "src/router.js", sharing.ADOPTED_FILE)
#: What `boot.js` can load. It refuses to import any other file.
LOADED = (".vue", ".ts", ".js", ".css")
#: What it tries after a path with no extension (`EXT`).
EXTENSIONS = ("", ".ts", ".js", ".vue", "/index.ts", "/index.js")
#: Any relative path in the text. Wider than an import on purpose: the compiler also makes one from
#: `<img src="./logo.js">`, and a module sent for nothing costs less than a page that does not open.
RELATIVE = re.compile(r"""(?<![\w./])\.{1,2}(?:/[^\s'"`,()<>]*)?(?=[\s'"`,()<>])""")
#: An import, whose path may also hold a space or a bracket.
IMPORT = re.compile(r"""\b(?:from|import)\s*(?:\(\s*)?(['"`])(\.[^'"`\n]*)\1""")
#: How a comment starts, and what ends it. One of a script counts at the start of a line only, so that
#: the `//` of an address or the `/*` of a glob is not taken for one.
COMMENT = re.compile(r"<!--|^[ \t]*(?://|/\*)", re.MULTILINE)
ENDS = {"<!--": "-->", "/*": "*/", "//": "\n"}


def only(tree: dict[str, str]) -> dict[str, str]:
	"""`tree` ({path: source}) without what the page can do without.

	Every `.vue` stays: the page takes the styles of each one, and the canvas shows each set in one. A
	file the code names and does not load comes empty, because `boot.js` opens no page whose code, a
	comment included, names a file that is not there.
	"""
	waiting = [path for path in tree if path.endswith(".vue") or path in ROOTS]
	kept = set(waiting)
	named = set()
	while waiting:
		path = waiting.pop()
		named |= _named(tree, path, tree[path])
		for found in _named(tree, path, _without_comments(tree[path])) - kept:
			if found.endswith(LOADED):
				kept.add(found)
				waiting.append(found)

	return {path: source if path in kept else "" for path, source in tree.items() if path in kept | named}


def _named(tree: dict, base: str, source: str) -> set[str]:
	"""The files of `tree` that `source`, the text of `base`, names by a relative path."""
	specs = {*RELATIVE.findall(source), *(spec for _, spec in IMPORT.findall(source))}
	return {found for spec in specs if (found := _resolve(tree, base, spec))}


def _resolve(tree: dict, base: str, spec: str) -> str | None:
	# Rooted, so a path that climbs too far stops at the top, the way `boot.js` reads one.
	target = posixpath.normpath(posixpath.join("/", posixpath.dirname(base), spec)).lstrip("/")
	return next((target + ext for ext in EXTENSIONS if target + ext in tree), None)


def _without_comments(source: str) -> str:
	parts, at = [], 0
	while start := COMMENT.search(source, at):
		mark = start[0].strip()
		end = source.find(ENDS[mark], start.end())
		if end < 0 and mark != "//":
			break  # never closed, so not a comment
		parts.append(source[at : start.start()])
		at = len(source) if end < 0 else end + len(ENDS[mark])
		parts.append("\n")

	return "".join(parts) + source[at:]
