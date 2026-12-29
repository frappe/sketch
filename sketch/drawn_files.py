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
#: Any relative path in the text. Wider than an import on purpose: the compiler also makes one from
#: `<img src="./logo.svg">`, and a file sent for nothing costs less than a page that does not open.
RELATIVE = re.compile(r"""(?<![\w./])\.{1,2}(?:/[^\s'"`,()<>]*)?(?=[\s'"`,()<>])""")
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
		for spec in RELATIVE.findall(tree[path]):
			found = _resolve(tree, path, spec)
			if found and found not in kept:
				kept.add(found)
				waiting.append(found)

	return {path: source for path, source in tree.items() if path in kept}


def _resolve(tree: dict, base: str, spec: str) -> str | None:
	target = posixpath.normpath(posixpath.join(posixpath.dirname(base), spec))
	return next((target + ext for ext in EXTENSIONS if target + ext in tree), None)
