# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Read the component tags of a Vue file, the way Vue's own parser splits them.

Python's `html.parser` lowercases every name, and in Vue `<Button>` is a
component while `<button>` is an element. So this is a small scanner that knows
what a Vue file holds: top-level blocks, imports, tags, attributes, comments and
`{{ }}`.

It is for hints, not for compiling. A file it cannot read gives no tags. It runs
on every write, on text an agent sent, so nothing here goes back over what it
has read: every pattern is possessive (`*+`) and every search starts where the
last one ended.
"""

import re
from collections.abc import Iterator
from typing import NamedTuple

OPENING = re.compile(r"<([A-Za-z][^\s/>]*+)")
CLOSING = re.compile(r"</([A-Za-z][^\s/>]*+)")

#: One attribute: its name, then its value when it has one. A quoted value may
#: hold `>`, new lines and the other quote.
ATTRIBUTE = re.compile(r"""[\s/]*+([^\s/>][^\s/>=]*+)(?:\s*+=\s*+(?:"[^"]*+"|'[^']*+'|[^\s>"'][^\s>]*+))?+""")
TAG_END = re.compile(r"[\s/]*+>")

#: What the text of a template can hold that is not text.
MARKUP = re.compile(r"<|\{\{")

#: Everything in these is text until their own closing tag.
TEXT_ONLY = ("script", "style", "textarea", "title")

JS_TOKEN = re.compile(r"""//|/\*|`|'(?:\\.|[^'\\\n])*+'?|"(?:\\.|[^"\\\n])*+"?""", re.DOTALL)
IMPORT = re.compile(r"(?<![\w$.])import(?![\w$])")
FROM = re.compile(r"(?<![\w$.])from\s*+(['\"])")
IMPORTED_NAME = re.compile(r"([\w$]++)(?:\s++as\s++([\w$]++))?+")


class Attribute(NamedTuple):
	name: str
	position: int


class Tag(NamedTuple):
	name: str
	position: int
	attributes: list[Attribute]


class Markup(NamedTuple):
	"""One tag as it stands in the text, opening (`<b>`), closing (`</b>`) or both (`<b />`)."""

	name: str
	position: int
	attributes: list[Attribute]
	opens: bool
	closes: bool


class VueFile:
	"""One `.vue` file: `imports`, then the tags of its template."""

	def __init__(self, source: str):
		self.source = source
		self.template = (0, 0)
		self.imports: dict[str, tuple[str, str]] = {}
		for name, attributes, start, end in self._blocks():
			if name == "script":
				self.imports |= imports(source[start:end])
			# A template in another language, such as pug, is not markup.
			elif name == "template" and not any(key == "lang" for key, _ in attributes):
				self.template = (start, end)

	def tags(self, wanted: set[str]) -> Iterator[Tag]:
		"""The template's opening tags whose name is in `wanted`, in order."""
		# Vue leaves everything inside `v-pre` as it is, and almost nobody uses it.
		if "v-pre" in self.source:
			return
		for tag in self._markup(*self.template, wanted):
			if tag.opens:
				yield Tag(tag.name, tag.position, tag.attributes)

	def _blocks(self) -> Iterator[tuple[str, list[Attribute], int, int]]:
		"""The top-level blocks: (name, attributes, start, end) of what is inside."""
		position = 0
		while (position := self.source.find("<", position)) >= 0:
			if self.source.startswith("<!--", position):
				position = self._after("-->", position)
			elif opening := OPENING.match(self.source, position):
				name = opening.group(1)
				attributes, position, closed = self._attributes(opening.end())
				if closed:
					continue
				end = (
					self._template_end(position)
					if name == "template"
					else self.source.find(f"</{name}", position)
				)
				if end < 0:
					return
				yield name, attributes, position, end
				position = end + 1
			else:
				position += 1

	def _template_end(self, start: int) -> int:
		"""Where the root template closes. It can hold others, one per slot."""
		depth = 1
		for tag in self._markup(start, len(self.source), {"template"}):
			depth += tag.opens - tag.closes
			if not depth:
				return tag.position
		return -1

	def _markup(self, position: int, end: int, wanted: set[str]) -> Iterator[Markup]:
		while found := MARKUP.search(self.source, position, end):
			position = found.start()
			if found.group() == "{{":
				position = self._after("}}", position)
			elif self.source.startswith("<!--", position):
				position = self._after("-->", position)
			elif opening := OPENING.match(self.source, position):
				name = opening.group(1)
				attributes, position, closed = self._attributes(opening.end(), keep=name in wanted)
				if name in wanted:
					yield Markup(name, opening.start(), attributes, True, closed)
				if name in TEXT_ONLY and not closed:
					position = self._after(f"</{name}", position)
			elif closing := CLOSING.match(self.source, position):
				if closing.group(1) in wanted:
					yield Markup(closing.group(1), position, [], False, True)
				position = closing.end()
			else:
				position += 1

	def _attributes(self, position: int, keep: bool = True) -> tuple[list[Attribute], int, bool]:
		"""(attributes, where the tag ends, whether it closes itself)."""
		attributes = []
		while found := ATTRIBUTE.match(self.source, position):
			if keep:
				attributes.append(Attribute(found.group(1), found.start(1)))
			position = found.end()

		ending = TAG_END.match(self.source, position)
		if not ending:
			return attributes, len(self.source), True
		return attributes, ending.end(), self.source[ending.end() - 2] == "/"

	def _after(self, text: str, position: int) -> int:
		found = self.source.find(text, position)
		return len(self.source) if found < 0 else found + len(text)


def imports(script: str) -> dict[str, tuple[str, str]]:
	"""What a script imports by name: {local name: (module, exported name)}.

	Default and namespace imports are left out, and so are types.
	"""
	code = _without_text(script)
	names, position = {}, 0
	for source in FROM.finditer(code):
		starts = [found.end() for found in IMPORT.finditer(code, position, source.start())]
		position = source.end()
		clause = code[starts[-1] : source.start()] if starts else ""
		inside = clause.partition("{")[2].partition("}")[0]
		if not inside or clause.lstrip().startswith("type ") or "'" in clause or '"' in clause:
			continue

		module = script[source.end() : script.find(source.group(1), source.end())]
		for part in inside.split(","):
			# `type X` leaves the pattern a second word that is not `as`, so it does not match.
			if named := IMPORTED_NAME.fullmatch(part.strip()):
				names[named.group(2) or named.group(1)] = (module, named.group(1))
	return names


def _without_text(script: str) -> str:
	"""The script with comments and the inside of strings blanked, at the same length."""
	pieces, position = [], 0
	while found := JS_TOKEN.search(script, position):
		start, end, first = found.start(), found.end(), found.group()[0]
		pieces.append(script[position:start])
		if first in "'\"":
			pieces.append((first + " " * (end - start - 2) + first)[: end - start])
		else:
			end = _text_end(script, found.group(), end)
			pieces.append(" " * (end - start))
		position = end

	pieces.append(script[position:])
	return "".join(pieces)


def _text_end(script: str, token: str, position: int) -> int:
	"""Where a comment or a template literal ends: the end of the script when it never does."""
	closing = {"//": "\n", "/*": "*/", "`": "`"}[token]
	while (position := script.find(closing, position)) >= 0:
		position += len(closing)
		if token != "`" or script[position - 2] != "\\":
			return position
	return len(script)
