# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Short-lived signatures that open one thing about one Prototype.

`check` opens the Viewer in a browser, so the browser needs a way in. This
module mints a signature over the Prototype hash id and an expiry, and checks
it again on the way back.

Sketch owns this instead of `frappe.utils.verified_command` for two reasons
(spec 7.2):

- `verify_request` calls `respond_as_web_page` on a bad signature. That is a
  rendered error page, not the 404 the Viewer must return.
- `get_signed_params` carries no expiry.

The signature covers the hash id, not the URL. Rename a slug or a username and
an old signature signs nothing.

A VIEW signature opens one thing: the Prototype's document for `check`, which
comes in as a Guest (sketch/checkd.py). Nothing a person uses carries one. The
Viewer's shell acts with the reader's session (sketch/viewer_api.py), and the
Prototype's frame holds no credential at all.

A REPORT signature opens nothing. The frame's response header carries one, the
Prototype's own code can read it there, and all it does is let that page say
which outside host it reached (sketch/outside_requests.py).
"""

import hashlib
import hmac
import time

from frappe.utils.verified_command import get_secret

DEFAULT_TTL = 60

#: The scope is inside the HMAC message, so a signature minted for
#: anything else, by an older build, verifies as nothing here. VIEW opens the
#: whole Viewer document, which carries the source tree. Only `check` mints
#: it, and it lives for `DEFAULT_TTL` seconds.
VIEW = "view"

#: The other scope. It opens nothing (`sketch.outside_requests`).
REPORT = "report"


def _digest(prototype_name: str, exp: int, scope: str) -> str:
	"""The hex HMAC-SHA256 over "<scope>:<name>:<exp>" with the site secret."""
	secret = get_secret()
	message = f"{scope}:{prototype_name}:{exp}"
	return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def _now() -> int:
	"""The current time in unix seconds. mint and verify share this clock."""
	return int(time.time())


def mint(prototype_name: str, ttl_seconds: int = DEFAULT_TTL, scope: str = VIEW) -> dict:
	"""Sign this Prototype for the next ttl_seconds.

	Returns {"exp": <int unix seconds>, "sig": <hex str>}.
	"""
	exp = _now() + int(ttl_seconds)
	return {"exp": exp, "sig": _digest(prototype_name, exp, scope)}


def verify(prototype_name: str, exp, sig, scope: str = VIEW) -> bool:
	"""True only for an unexpired signature over this hash id, minted for this scope.

	Never raises. A malformed exp or sig is False, not an error.
	"""
	if not prototype_name or not exp or not sig:
		return False

	try:
		expiry = int(str(exp).strip())
		given = str(sig).strip()
	except (TypeError, ValueError):
		return False

	if expiry < _now():
		return False

	try:
		return hmac.compare_digest(given, _digest(prototype_name, expiry, scope))
	except (TypeError, ValueError):
		return False
