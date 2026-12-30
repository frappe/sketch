# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from sketch.silent_save import SilentSave


class SketchPrototypeVersion(SilentSave, Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		author: DF.Data | None
		changes: DF.Code | None
		files_added: DF.Int
		files_deleted: DF.Int
		files_modified: DF.Int
		kind: DF.Literal["Request", "Restore", "Created"]
		manifest: DF.Code | None
		prompt: DF.Code
		prototype: DF.Link
		restored_from: DF.Int
		sequence: DF.Int
		summary: DF.Code | None
	# end: auto-generated types
