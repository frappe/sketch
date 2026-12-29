# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The skills Sketch serves, read from `sketch/skill/<name>/`.

Two ways out, same files:

- The MCP Skills extension (`io.modelcontextprotocol/skills`, SEP-2640):
  `skills/list`, `skills/get` and `resources/read` on `skill://<name>/<path>`
  URIs. Each entry's manifest is computed from the bytes `read` serves, so a
  host's digest check always passes.
- `get_skill`, for clients without the extension: the skills to read before
  building, in one text. Any other skill or file is one more call away, and so is
  a skill in `ALONE`, which the guide only names.

A skill folder holds `SKILL.md` and an optional `references/` folder. The
folder name is the skill's `name`, and SEP-2640 requires the two to match, so
`catalog()` refuses a skill whose frontmatter says otherwise.
"""

import hashlib
import os

import frappe
import yaml

SCHEME = "skill://"
EXTENSION = "io.modelcontextprotocol/skills"

#: What `get_skill` answers with when it is called with no arguments: all an
#: agent needs before it builds. Agents cut long tool results (Codex drops the
#: middle of anything over 10,000 tokens), so this stays under GUIDE_LIMIT.
GUIDE_SKILLS = ("brief", "prototype", "design", "variants")

#: References the guide carries after their skill.
GUIDE_REFERENCES = {"design": ("references/example.md",)}

#: Characters. About 9,000 tokens of this mix of prose and code.
GUIDE_LIMIT = 34_000

#: Skills that are all their job needs. The guide names them first and leaves
#: their text out: somebody who makes a page needs none of the guide.
ALONE = ("page",)

MIME_TYPES = {".md": "text/markdown", ".json": "application/json", ".txt": "text/plain"}


class UnknownSkill(Exception):
	"""A skill or file this server does not serve. JSON-RPC answers -32602."""


def root() -> str:
	return os.path.join(frappe.get_app_path("sketch"), "skill")


def skill_names() -> list[str]:
	"""Every folder under `sketch/skill/` that holds a SKILL.md, sorted."""
	base = root()
	return sorted(
		name
		for name in os.listdir(base)
		if os.path.isfile(os.path.join(base, name, "SKILL.md"))
	)


def files_of(name: str) -> list[str]:
	"""Every file of one skill, as paths relative to its folder, sorted.

	SKILL.md first, so a manifest reads in the order a host loads it.
	"""
	folder = os.path.join(root(), name)
	found = []
	for dirpath, dirnames, filenames in os.walk(folder):
		dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
		for filename in filenames:
			if filename.startswith("."):
				continue
			found.append(os.path.relpath(os.path.join(dirpath, filename), folder).replace(os.sep, "/"))

	return sorted(found, key=lambda path: (path != "SKILL.md", path))


def frontmatter(text: str) -> tuple[dict, str]:
	"""The YAML frontmatter as a dict, and the body after it."""
	if not text.startswith("---\n"):
		raise ValueError("SKILL.md must begin with YAML frontmatter")
	end = text.index("\n---\n", 4)
	meta = yaml.safe_load(text[4:end]) or {}
	if not isinstance(meta, dict):
		raise ValueError("SKILL.md frontmatter must be a mapping")

	return meta, text[end + len("\n---\n") :].lstrip("\n")


def uri(name: str, path: str = "SKILL.md") -> str:
	return f"{SCHEME}{name}/{path}"


def parse_uri(value) -> tuple[str, str]:
	"""(skill name, file path) for a URI this server serves, else UnknownSkill."""
	if not isinstance(value, str) or not value.startswith(SCHEME):
		raise UnknownSkill(f"Unknown skill resource: {value}")
	name, _, path = value[len(SCHEME) :].partition("/")
	if name not in skill_names() or path not in files_of(name):
		raise UnknownSkill(f"Unknown skill resource: {value}")

	return name, path


def read_bytes(name: str, path: str) -> bytes:
	with open(os.path.join(root(), name, path), "rb") as handle:
		return handle.read()


def entry(name: str) -> dict:
	"""One skills/list entry: the SKILL.md URI, its frontmatter, the manifest."""
	meta, _ = frontmatter(read_bytes(name, "SKILL.md").decode("utf-8"))
	if meta.get("name") != name:
		raise ValueError(f"skill folder {name} declares name {meta.get('name')!r}")

	manifest = []
	for path in files_of(name):
		data = read_bytes(name, path)
		manifest.append(
			{
				"uri": uri(name, path),
				"digest": "sha256:" + hashlib.sha256(data).hexdigest(),
				"size": len(data),
			}
		)

	return {"uri": uri(name), "frontmatter": meta, "resources": manifest}


def catalog() -> list[dict]:
	return [entry(name) for name in skill_names()]


def get(value) -> dict:
	"""The entry for a SKILL.md URI. Any other URI is an unknown skill."""
	name, path = parse_uri(value)
	if path != "SKILL.md":
		raise UnknownSkill(f"Not a skill: {value}. Pass the skill's SKILL.md URI.")

	return entry(name)


def mime_type(path: str) -> str:
	return MIME_TYPES.get(os.path.splitext(path)[1], "text/plain")


def read(value) -> dict:
	"""One resources/read content item, text exactly as the manifest hashed it."""
	name, path = parse_uri(value)
	return {"uri": value, "mimeType": mime_type(path), "text": read_bytes(name, path).decode("utf-8")}


def resource_list() -> list[dict]:
	"""Every skill file as a plain resource, for resources/list."""
	resources = []
	for name in skill_names():
		meta, _ = frontmatter(read_bytes(name, "SKILL.md").decode("utf-8"))
		for path in files_of(name):
			item = {
				"uri": uri(name, path),
				"name": name if path == "SKILL.md" else f"{name}/{path}",
				"mimeType": mime_type(path),
				"size": len(read_bytes(name, path)),
			}
			if path == "SKILL.md":
				item["description"] = meta.get("description", "")
			resources.append(item)

	return resources


def guide() -> str:
	"""What to read before building a prototype, for `get_skill` with no arguments."""
	parts = [
		"# Sketch skills\n\n"
		"Read all of this before you write a file. A file it names as "
		"`references/<file>` is one more `get_skill` call away, with "
		'`{"file": "<skill>/references/<file>"}`.\n\n'
		"Something people read, and not an app? One skill is all it needs. Read it with "
		'`{"file": "<skill>/SKILL.md"}` and skip the rest:\n\n'
		+ "\n".join(f"- `{name}`: {skill_description(name)}" for name in ALONE)
	]
	for name in GUIDE_SKILLS:
		_, body = frontmatter(read_bytes(name, "SKILL.md").decode("utf-8"))
		parts.append(f"<!-- skill: {name} -->\n\n{body.strip()}")
		for path in GUIDE_REFERENCES.get(name, ()):
			parts.append(f"<!-- {name}/{path} -->\n\n{read_bytes(name, path).decode('utf-8').strip()}")

	others = [name for name in skill_names() if name not in (*GUIDE_SKILLS, *ALONE)]
	parts.append(
		"## Other skills\n\n"
		'Read one with `{"file": "<skill>"}` when the task calls for it.\n\n'
		+ "\n".join(f"- `{name}`: {skill_description(name)}" for name in others)
	)

	return "\n\n---\n\n".join(parts) + "\n"


def skill_description(name: str) -> str:
	meta, _ = frontmatter(read_bytes(name, "SKILL.md").decode("utf-8"))
	return str(meta.get("description", "")).split(". ")[0].rstrip(".") + "."


def file_text(path) -> str:
	"""One file by `<skill>/<path>`, or a skill by its name, for `get_skill` with `file`."""
	if not isinstance(path, str) or not path:
		raise UnknownSkill(f"Unknown skill file: {path}. Pass a skill name such as review, or a file such as design/references/lists.md.")
	name, _, rest = path.partition("/")
	return read(uri(name, rest or "SKILL.md"))["text"]
