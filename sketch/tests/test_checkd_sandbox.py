# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The check browser gives up its sandbox only on a server that cannot run one (`checkd/launch.mjs`).

`checkd_sandbox.mjs` starts a stand-in browser three times per case and prints how it was started each
time: "sandbox" or "open". Needs node alone. Skips without it, and a skip is not a pass.
"""

import json
import shutil
import unittest

from frappe.tests import UnitTestCase

from sketch.tests import utils

SCRIPT = "checkd_sandbox.mjs"


class TestCheckdSandbox(UnitTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not shutil.which("node"):
			raise unittest.SkipTest("node is not installed")

		run = utils.run_node(SCRIPT, timeout=60)
		if run.returncode != 0:
			raise AssertionError(f"{SCRIPT} failed:\n{run.stdout[-4000:]}\n{run.stderr[-4000:]}")
		cls.answers = json.loads(run.stdout)

	def test_every_browser_starts_in_the_sandbox(self):
		self.assertEqual(self.answers["works"], {"starts": ["sandbox"] * 3, "answers": ["--x"] * 3})

	def test_a_server_that_cannot_run_it_still_answers(self):
		"""It is tried once. The browsers after that start without it at once."""
		for words in ("playwright", "chromium"):
			with self.subTest(words=words):
				self.assertEqual(
					self.answers[words],
					{"starts": ["sandbox", "open", "open", "open"], "answers": ["--x"] * 3},
				)

	def test_any_other_failure_keeps_the_sandbox(self):
		"""That check fails, and the browsers after it start in the sandbox as before."""
		answer = self.answers["timeout"]
		self.assertEqual(answer["starts"], ["sandbox"] * 3)
		self.assertIn("Timeout", answer["answers"][0])
		self.assertEqual(answer["answers"][1:], ["--x"] * 2)
