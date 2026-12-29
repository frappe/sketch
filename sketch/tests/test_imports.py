# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

import os
import subprocess
import sys

import frappe
from frappe.tests import IntegrationTestCase

START = """
import sys

import frappe

frappe.init(sys.argv[1], sites_path=sys.argv[2])
"""

#: Imports each module of the app as if it were the first one a process asks for, and names those that cannot be.
EACH_MODULE_FIRST = """
import importlib, pkgutil

import sketch

names = [module.name for module in pkgutil.walk_packages(sketch.__path__, "sketch.")]
for name in names:
	if name.startswith("sketch.tests"):
		continue
	for loaded in [key for key in sys.modules if key.split(".")[0] == "sketch"]:
		del sys.modules[loaded]
	try:
		importlib.import_module(name)
	except ImportError as error:
		print(name, error)
"""


class TestImports(IntegrationTestCase):
	"""A web or background process may start with any module: a hook, a page, an API call."""

	def in_a_new_process(self, code: str) -> str:
		app = os.path.dirname(frappe.get_app_path("sketch"))
		run = subprocess.run(
			[sys.executable, "-c", START + code, frappe.local.site, os.path.abspath(frappe.local.sites_path)],
			capture_output=True,
			text=True,
			timeout=120,
			env={**os.environ, "PYTHONPATH": app},
		)
		self.assertEqual(run.returncode, 0, run.stderr[-2000:])
		return run.stdout

	def test_the_user_hooks_come_first(self):
		self.in_a_new_process("import sketch.user_hooks")

	def test_every_module_can_come_first(self):
		self.assertEqual(self.in_a_new_process(EACH_MODULE_FIRST), "")
