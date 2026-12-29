# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Add `User.sketch_needs_welcome`. Every existing account gets 0 and never sees the username step."""

from sketch.install import setup_welcome_field


def execute():
	setup_welcome_field()
