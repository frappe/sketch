# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Only Sketch and core write `User.social_logins` and the fields Sketch adds to User. Safe to run again."""

from sketch import install


def execute():
	install.setup_profile_fields()
	install.setup_source_field()
	install.setup_welcome_field()
	install.lock_social_logins()
