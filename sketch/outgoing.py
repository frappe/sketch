# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""A Prototype's files as they leave Sketch: to the Viewer, a file reader, a zip, a fork and an agent.

Everything that hands files to a person reads them here, never from `prototype_files`. The registry of
adopted variants names who made each one, and it may not name someone who is gone (`sharing.readable`).
The disk keeps what was written: undo and restore need it, so the server's own code reads that.
"""

from sketch import prototype_files, sharing


def file(name: str, path: str) -> dict:
	"""One file for a browser (`prototype_files.read_text`)."""
	return prototype_files.read_text(name, path, instead=sharing.readable(name))


def files(name: str, paths: list[str]) -> list[dict]:
	"""The named files, whole (`prototype_files.read_files`)."""
	return prototype_files.read_files(name, paths, instead=sharing.readable(name))


def tree(name: str) -> dict[str, str]:
	"""Every file as {path: source} (`prototype_files.read_tree`)."""
	return prototype_files.read_tree(name, instead=sharing.readable(name))


def archive(name: str, folder: str) -> bytes:
	"""Every file in one zip (`prototype_files.zip_bytes`)."""
	return prototype_files.zip_bytes(name, folder, instead=sharing.readable(name))
