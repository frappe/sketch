# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The files a Prototype's page is drawn from, for a visitor who may open it and not read its source.

The browser compiles the page (`runtime/viewer/boot.js`), so whoever opens a Prototype gets the code
it is drawn from. Someone in through a link may not take the source (`sharing.can_take`), so they get
that much and nothing else: no notes, no README, no module nothing names.
"""

import posixpath
import re
from urllib.parse import unquote

from sketch import sharing

#: What `boot.js` reads by name.
ROOTS = ("src/router.ts", "src/router.js", sharing.ADOPTED_FILE)
#: What `boot.js` can load. It refuses to import any other file.
LOADED = (".vue", ".ts", ".js", ".css")
#: What it tries after a path with no extension (`EXT`).
EXTENSIONS = ("", ".ts", ".js", ".vue", "/index.ts", "/index.js")
#: Any relative path in the text. Wider than an import on purpose: the compiler also makes one from
#: `<img src="./logo.js">`, and a module sent for nothing costs less than a picture that is not there.
RELATIVE = re.compile(r"""(?<![\w./])\.{1,2}/[^\s'"`,()<>]*""")
#: One in quotes, which may also hold a space or a bracket, and end in the `#part` of a picture.
QUOTED = re.compile(r"""(['"`])(\.(?!\.?\1)[^'"`#\n]*)(?:#[^'"`\n]*)?\1""")
#: A folder's own index. Only right after these words: a lone dot is all over ordinary code.
DOTS = re.compile(r"""\b(?:from|import)\s*(?:\(\s*)?(['"`])(\.{1,2})\1""")
WORD = re.compile(r"\w+")
#: How a comment starts, and what ends it. One of a script counts at the start of a line only, so that
#: the `//` of an address or the `/*` of a glob is not taken for one.
SCRIPT_COMMENT = re.compile(r"^[ \t]*(?://|/\*)", re.MULTILINE)
COMMENT = re.compile(r"<!--|" + SCRIPT_COMMENT.pattern, re.MULTILINE)
ENDS = {"<!--": "-->", "/*": "*/", "//": "\n"}


def only(tree: dict[str, str]) -> dict[str, str]:
	"""`tree` ({path: source}) without what the page can do without.

	Every `.vue` stays: the page takes the styles of each one, and the canvas shows each set in one. A
	file the code may name and does not load comes empty, because `boot.js` opens no page whose code, a
	comment included, names a file that is not there.
	"""
	waiting = [path for path in tree if path.endswith(".vue") or path in ROOTS]
	kept = set(waiting)
	while waiting:
		path = waiting.pop()
		for found in _loads(tree, path) - kept:
			kept.add(found)
			waiting.append(found)

	# By the words of its name, not by a path read out of the text: a spelling `_loads` misses costs one
	# file its content, and never the whole page.
	words = set()
	for path in kept:
		words.update(WORD.findall(tree[path]), WORD.findall(unquote(tree[path])))
	named = {path for path in tree if _name(path) <= words}
	return {path: source if path in kept else "" for path, source in tree.items() if path in kept | named}


def _loads(tree: dict, base: str) -> set[str]:
	"""The files of `tree` that `base` loads by a relative path."""
	code = _without_comments(base, tree[base])
	specs = {*RELATIVE.findall(code), *(spec for _, spec in QUOTED.findall(code) + DOTS.findall(code))}
	return {found for spec in specs if (found := _resolve(tree, base, spec)) and found.endswith(LOADED)}


def _resolve(tree: dict, base: str, spec: str) -> str | None:
	# Rooted, so a path that climbs too far stops at the top, the way `boot.js` reads one.
	target = posixpath.normpath(posixpath.join("/", posixpath.dirname(base), spec)).lstrip("/")
	return next((target + ext for ext in EXTENSIONS if target + ext in tree), None)


def _name(path: str) -> set[str]:
	"""The words in this file's name, without an extension an import may leave out."""
	name = posixpath.basename(path)
	stem, extension = posixpath.splitext(name)
	if extension not in EXTENSIONS:
		return set(WORD.findall(name))
	return set() if stem == "index" else set(WORD.findall(stem))  # `from '.'` has no word for an index


def _without_comments(path: str, source: str) -> str:
	comment = COMMENT if path.endswith(".vue") else SCRIPT_COMMENT
	last = {mark: source.rfind(end) for mark, end in ENDS.items()}
	parts, at, search_from = [], 0, 0
	while start := comment.search(source, search_from):
		mark, search_from = start[0].strip(), start.end()
		if last[mark] < search_from and mark != "//":
			continue  # never closed, so not a comment
		parts.append(source[at : start.start()])
		end = source.find(ENDS[mark], search_from)
		at = search_from = len(source) if end < 0 else end + len(ENDS[mark])
		parts.append("\n")

	return "".join(parts) + source[at:]
