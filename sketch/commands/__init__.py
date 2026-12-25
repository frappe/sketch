# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The `bench` commands of this app, one module each. Frappe reads the list called `commands`.

This was the funnel's one file, and `feat/outside-request-log` reads its functions here, so they stay at this name.
"""

from sketch.commands import funnel, prepare
from sketch.commands.funnel import *

commands = [*funnel.commands, *prepare.commands]
