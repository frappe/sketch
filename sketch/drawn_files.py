# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The files a Prototype's page is drawn from, for a visitor who may open it and not read its source.

The browser compiles the page (`runtime/viewer/boot.js`), so whoever opens a Prototype gets the code
it is drawn from. Someone in through a link may not take the source (`sharing.can_take`), so they get
that much and nothing else: no notes, no README, no module nothing imports.
"""

import posixpath
import re

from sketch import sharing

#: What `boot.js` reads by name.
ROOTS = ("src/router.ts", "src/router.js", sharing.ADOPTED_FILE)
#: What the page can load by path. `boot.js` refuses to import anything else.
LOADED = (".vue", ".ts", ".js", ".css")
#: A comment, which names files without using them. One starts a line or follows a space, so the `//` of an
#: address and the `/*` of a glob are not taken for one.
COMMENT = re.compile(r"<!--.*?-->|(?<!\S)/\*.*?\*/|(?<!\S)//[^\n]*", re.DOTALL)
#: Where a path is used: an import in any form, and the attributes the compiler makes an import from.
IMPORT = re.compile(r"""\b(?:from|import|require)\s*\(?\s*(['"`])([^'"`\n]+)\1""")
ATTRIBUTE = re.compile(r"""\b(?:src|srcset|href|poster)\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+)""")
#: What `boot.js` tries after a path with no extension (`EXT`).
EXTENSIONS = ("", ".ts", ".js", ".vue", "/index.ts", "/index.js")


def only(tree: dict[str, str]) -> dict[str, str]:
	"""`tree` ({path: source}) without the files the page can do without.

	Every `.vue` stays: the page takes the styles of each one, and the canvas shows each set in one.
	"""
	waiting = [path for path in tree if path.endswith(".vue") or path in ROOTS]
	kept = set(waiting)
	while waiting:
		path = waiting.pop()
		for spec in _used(tree[path]):
			found = _resolve(tree, path, spec)
			if found and found not in kept:
				kept.add(found)
				waiting.append(found)

	return {path: source for path, source in tree.items() if path in kept}


def _used(source: str) -> list[str]:
	"""The relative paths a source uses. A `srcset` holds several, each with its size."""
	source = COMMENT.sub(" ", source)
	imports = [spec for _, spec in IMPORT.findall(source)]
	assets = [spec for value in ATTRIBUTE.findall(source) for spec in re.split(r"[\s,]+", value.strip("\"'"))]
	return [spec for spec in imports + assets if spec.startswith(".")]


def _resolve(tree: dict, base: str, spec: str) -> str | None:
	target = posixpath.normpath(posixpath.join(posixpath.dirname(base), spec))
	found = next((target + ext for ext in EXTENSIONS if target + ext in tree), None)
	return found if found and found.endswith(LOADED) else None
