# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""The Viewer page_renderer on /u/<username>/<slug>.

The Viewer is two documents. /u/<username>/<slug> is the shell: Sketch's own
page on Sketch's origin, with the reader's session, drawing the toolbar,
comments, notes, the Demo pill and the tile menus. It holds no Prototype
source. It frames the same URL with ?frame=1, which is the Prototype itself,
sandboxed into an opaque origin and holding nothing that can act as anyone.
`check` opens the frame's document directly, with a short-lived signed URL
(?exp&sig), because it comes in as a Guest.

There is no files endpoint. The frame's document is the only door, and it
carries the Prototype source tree inside the page.

It reads the pinned Runtime's own viewer.html from disk and substitutes one
slot (spec 6.1), plus the static <title> for the link preview tags. It does not rebuild the document from manifest.json: that
would make one document serve every Pin and re-derive the import map the build
already wrote correctly.

It decides "may you see this" and nothing else (spec 6.5). Every fact about the
tree is the Viewer's to report, because `check` reads the Viewer.
"""

import json
import os

import frappe
from frappe.utils import escape_html
from frappe.website.page_renderers.base_renderer import BaseRenderer

from sketch import (
	access,
	annotations,
	badges,
	build_state,
	comments,
	drawn_files,
	email_invites,
	map_file,
	maps,
	organisation,
	outgoing,
	prototype,
	prototype_files,
	prototype_theme,
	runtime_assets,
	share_link,
	sharing,
	signature,
	thumbnail,
	thumbnails,
	variant_order,
	welcome,
)
from sketch.install import ICON_LINK
from sketch.www import sketch as sketch_page

#: The literal build.sh stamps into each per-Pin viewer.html (contract 4).
SLOT = "SKETCH_DATA"

#: The static title every Runtime's viewer.html ships. `head_html` replaces it.
TITLE = "<title>Prototype</title>"

#: The size checkd captures a Thumbnail at (checkd/check-lib.mjs VIEWPORT).
THUMBNAIL_SIZE = (1280, 800)

#: Spec 6.4. Frappe sets neither, so without them any site could embed a
#: Prototype, and a browser could serve a stale tree.
HEADERS = {
	"Cache-Control": "no-store",
	"Content-Security-Policy": "frame-ancestors 'self'",
	"Content-Type": "text/html; charset=utf-8",
}

#: The sandbox every caller gets, prefixed to the CSP above. It drops the
#: document into an opaque origin: no cookies, no same-origin read, no access
#: to the SPA csrf_token. A Prototype is JavaScript one user wrote, and without
#: this it runs on the app origin with the reader's session, which is enough to
#: read that session's agent token.
#:
#: The three tokens are what the shipped code needs, measured in Chromium:
#:
#: - allow-scripts: boot.js compiles each file through `new Function`.
#: - allow-forms: without it the form submission algorithm returns before the
#:   submit event, so a `<form @submit.prevent>` handler never runs.
#: - allow-popups: without it a `target="_blank"` link is blocked. The popup
#:   inherits the sandbox, so it opens in an opaque origin too.
#:
#: allow-same-origin must never join them. It hands the app origin back and
#: undoes the whole control.
SANDBOX = "sandbox allow-scripts allow-forms allow-popups"

#: The prefix build.sh stamps into every absolute URL in viewer.html, up to but
#: not including the Pin. `sandboxed_document` moves them off it.
ASSET_PREFIX = "/assets/sketch/runtimes/"

THEMES = ("light", "dark")

#: The shell runs Sketch's own code on Sketch's origin with the reader's session, so it is never
#: sandboxed and never framed. It may frame one thing: the Prototype, from this origin.
SHELL_HEADERS = {
	"Cache-Control": "no-store",
	"Content-Security-Policy": "frame-ancestors 'none'; frame-src 'self'; object-src 'none'; base-uri 'self'",
	"Content-Type": "text/html; charset=utf-8",
	# The shell's address may hold a link's secret (`sketch.share_link`). The frame reads its
	# `document.referrer`, and every request logs one, so they get the origin and no more.
	"Referrer-Policy": "strict-origin",
}

#: The shell's page, as the frontend build writes it (frontend/viewer.html). It sits beside the SPA's
#: bundle in public/frontend, because that folder ships in prebuilt assets and a templates path does not.
SHELL_HTML = ("public", "frontend", "viewer.html")

#: The map's page (frontend/map.html), beside it and built the same way.
MAP_HTML = ("public", "frontend", "map.html")

#: What `request_mode` calls the two, which a person opens. Everything else is asked for by one of them, or by Sketch.
OWN_PAGES = ("shell", "map")

#: The literal frontend/viewer.html and frontend/map.html carry once, for the page's boot JSON.
SHELL_SLOT = "SKETCH_SHELL"

#: The page for a prototype this person cannot open, and the slot for its boot JSON (frontend/closed.html).
CLOSED_HTML = ("public", "frontend", "closed.html")
CLOSED_SLOT = "SKETCH_CLOSED"


def to_json(payload) -> str:
	"""JSON for an inline <script> block.

	Escapes "<" as \\u003c, and ">" and "&" with it. Every Vue SFC with a script
	block ends with "</script>", which closes the JSON block early and breaks
	the Viewer on the most ordinary file a Prototype can hold. frappe.as_json
	does not do this (trap 1).
	"""
	text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
	return text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def runtime_html_path(pin: str) -> str | None:
	"""Absolute path to the pinned Runtime's viewer.html.

	None when pin is empty or steps outside the runtimes folder.
	"""
	if not pin or "/" in pin or "\\" in pin or pin.startswith("."):
		return None

	return frappe.get_app_path("sketch", "public", "runtimes", pin, "viewer.html")


def remember_page() -> None:
	"""Bring this visitor back here once they have signed in.

	The cookie that remembers the page can be read by scripts, and `?key=` is out of the address by now
	(`share_link.before_request`). A good secret has already let this browser in.
	"""
	sketch_page.remember_path(frappe.request.full_path.rstrip("?"))


def url_theme() -> str | None:
	"""The theme URL parameter, when it is light or dark.

	Anything else, including "system", is None. The Viewer then resolves the
	theme client side: the person's prototype theme (the shell's
	`prototype_theme`, handed to the frame as `pref`), the visit's choice for a
	Guest, then the browser preference (spec 12, decision 84).
	"""
	value = (frappe.form_dict.get("theme") or "").strip().lower()
	return value if value in THEMES else None


class SketchViewerRenderer(BaseRenderer):
	"""Serves a Prototype at /u/<username>/<slug>.

	can_render() runs the auth ladder (spec 6.3):

	    path does not resolve to a Prototype  -> refuse (404)
	    the caller may open it                -> serve (`sharing.can_view`)
	    valid unexpired `check` signature     -> serve
	    signed in, commented here while they
	      could open it                       -> a page saying who made it private (403)
	    otherwise                             -> refuse (404)

	A refused visitor to the shell gets a page that says what to do next
	(`refuses`, `render_closed`). Signed out it is to sign in, because someone
	invited may only be signed out. Both refusals get the same answer, so
	neither says which it was.
	Anything else refused (the frame, a signed URL) gets Frappe's own 404.

	The same ladder runs for the shell and for its frame (?frame=1), so the
	frame's own request is checked again with the reader's cookie.

	A bad or expired signature is not an error. It falls through, so a stale
	link to a public Prototype still works and a private one still answers 404.
	The refusal is 404, never 403, for everyone but a former commenter: a 403
	confirms the URL exists, and that person has already seen it (decision 46).
	"""

	def __init__(self, path=None, http_status_code=None):
		super().__init__(path=path, http_status_code=http_status_code)
		self.doc = None
		self.username = ""
		self.is_owner = False
		self.former_commenter = False
		self.refused = False
		self.mode = "shell"
		#: True only for a signature that verified on this request. `mode` says what was asked for, never who may have it.
		self.signed = False

	def request_mode(self) -> str:
		"""Which response this request gets.

		check  the Guest `check` request (?exp&sig): the Prototype's document, with no chrome
		frame  ?frame=1, the shell's iframe: the Prototype and nothing that can act as anyone
		map    ?map=1: Sketch's page with the map of the Prototype (sketch/maps.py), which runs none of its code
		shell  everything else: Sketch's page around the iframe
		"""
		if frappe.form_dict.get("sig"):
			return "check"

		if frappe.form_dict.get("frame") == "1":
			return "frame"

		return "map" if frappe.form_dict.get("map") == "1" else "shell"

	def can_render(self) -> bool:
		"""True only when this path is a Prototype the caller may see."""
		if self.path.startswith("u/"):
			# A guest's 404 must not prevent the owner from opening this URL.
			frappe.local.no_cache = True

		parts = self.path.split("/")
		if len(parts) != 3 or parts[0] != "u" or not parts[1] or not parts[2]:
			return False

		self.doc = prototype.resolve_public(parts[1], parts[2])
		if not self.doc:
			return self.refuses()

		self.username = parts[1]
		self.is_owner = frappe.session.user == self.doc.owner
		self.mode = self.request_mode()
		if self.mode == "map" and self.doc.is_page:
			# A Page is read, not looked over: it has no map.
			self.mode = "shell"
		if self.mode in OWN_PAGES:
			# The one place the secret is read. The frame and everything else come with the cookie it sets.
			share_link.open_with(self.doc.name, self.doc.link_key)
		self.signed = signature.verify(
			self.doc.name, frappe.form_dict.get("exp"), frappe.form_dict.get("sig")
		)
		if self.signed or sharing.can_view(self.doc.name, frappe.session.user):
			return True

		# The frame is never a person's page: the shell around it has already said "made private".
		self.former_commenter = self.mode != "frame" and self.is_former_commenter()
		return self.former_commenter or self.refuses()

	def refuses(self) -> bool:
		"""True when a person came to the shell or the map of a Prototype they cannot open, or that is not there.

		A page inside a frame keeps its 404. When a Prototype's own code navigates its frame, Chromium
		sends no cookie, and that must not ask someone who is signed in to sign in.
		"""
		request = getattr(frappe.local, "request", None)
		if request and self.request_mode() in OWN_PAGES:
			self.refused = request.headers.get("Sec-Fetch-Dest") != "iframe"
		return self.refused

	def is_former_commenter(self) -> bool:
		"""True for a signed-in person who commented here and cannot open it now. `can_render` has asked `can_view`."""
		if frappe.session.user == "Guest":
			return False

		username = sharing.username_of(frappe.session.user)
		return bool(username) and bool(
			frappe.db.exists(comments.COMMENT, {"prototype": self.doc.name, "author": username})
		)

	def response_headers(self) -> dict:
		"""The response headers for this caller. can_render() ran first.

		Not `headers`: BaseRenderer.__init__ sets `self.headers = None`, and an
		instance attribute shadows a method of the same name.

		This is the Prototype's document (the frame, and `check`). Every
		caller gets the sandbox, the owner as well. Ownership says who holds
		the tree, never who wrote the code in it: `sketch.api.fork_prototype`
		copies another user's public tree, word for word, into a Prototype the
		caller owns. An owner exemption therefore hands a stranger's JavaScript
		the app origin and the reader's session, which is the whole attack the
		sandbox exists to stop. One rule for every caller is one rule to check.

		The shell around it is Sketch's own code and takes SHELL_HEADERS instead.
		"""
		headers = {**HEADERS, **prototype.robots(self.doc)}
		headers["Content-Security-Policy"] = f"{SANDBOX}; {HEADERS['Content-Security-Policy']}"

		return headers

	def sandboxed_document(self, document: str) -> str:
		"""The Runtime document with its own URLs moved off /assets.

		An opaque origin makes every http URL cross-origin, and a module script
		and an @font-face request are both fetched in CORS mode, so boot.js and
		Inter both need Access-Control-Allow-Origin. /assets is
		SharedDataMiddleware in development and nginx in production, so no hook
		of this app can put that header on it. `sketch/runtime_assets.py`
		serves the same bytes with it.

		Every caller reads the Runtime this way, because every caller is
		sandboxed (`response_headers`).
		"""
		return document.replace(f"{ASSET_PREFIX}{self.doc.pin}/", runtime_assets.url_prefix(self.doc.pin))

	def render(self):
		"""The shell, or the pinned Runtime document with the tree in the data slot."""
		if self.mode in OWN_PAGES and welcome.pending(frappe.session.user):
			# Comments are stored by username, so a new account picks one before it reads anything here,
			# and comes back to this page after.
			remember_page()
			return self.build_response("", 302, {"Location": welcome.PATH})

		if self.former_commenter:
			return self.render_closed(403, first_name_of(self.doc.owner))

		if self.refused:
			return self.render_closed(404)

		if self.mode == "map":
			# Not counted as an open: the reader comes from the Prototype's page, or goes on to it.
			return self.render_page(MAP_HTML, self.map_payload)

		if self.mode == "shell":
			return self.render_shell()

		# The two error branches below carry no Prototype source and run no
		# script, so the sandbox changes nothing a reader sees. They still take
		# the same headers as the document: one rule for the whole renderer is
		# one rule to check.
		path = runtime_html_path(self.doc.pin)
		if not path or not os.path.isfile(path):
			# Trap 11. Never a blank iframe.
			return self.build_response(missing_runtime_html(self.doc.pin), 500, self.response_headers())

		with open(path, encoding="utf-8") as handle:
			document = handle.read()

		count = document.count(SLOT)
		if count != 1:
			# Contract 4. One occurrence, or the substitution lands somewhere
			# else and the page breaks in a way that is hard to read.
			return self.build_response(bad_slot_html(self.doc.pin, count), 500, self.response_headers())

		document = document.replace(TITLE, self.head_html(), 1)
		body = self.sandboxed_document(document.replace(SLOT, to_json(self.frame_payload()), 1))
		if self.mode == "check":
			# Sketch drives that browser itself: an event for the counts, and no reader's badges.
			self.count_open()

		# The frame is not counted: the shell counted this open, and the frame is the same reader a moment later.
		return self.build_response(body, 200, self.response_headers())

	def count_open(self) -> None:
		"""Record one open of this Prototype: the reader's badges and the Viewer event.

		The `sig` test comes first, and it has to. A check arrives as a Guest
		carrying the signature, so `is_owner` is false for it, and without this
		test every check would be counted as a stranger reading a public link.
		"""
		from sketch import events

		if not frappe.form_dict.get("sig"):
			# An invited editor who opens it has seen the invitation and any default made of their variant.
			badges.opened(self.doc.name, frappe.session.user)
			# A page load is a GET, which Frappe never commits. Without this the mark is rolled back and the
			# invitation stays news for ever.
			frappe.db.commit()

		if frappe.form_dict.get("sig"):
			# The map's recorder comes the same way, and is not an agent's check.
			if frappe.form_dict.get("record") != "1":
				events.record(events.VIEWER_OPEN, prototype=self.doc.name, detail="check")
			return

		# Counting may never break the page: anything that fails here skips the count.
		try:
			self.count_visit()
		except Exception:
			frappe.logger("sketch.events").error("could not count a Viewer open", exc_info=True)

	def count_visit(self) -> None:
		"""The Viewer event and the visit for a reader's open (not a check)."""
		from sketch import events, visits

		# A link preview (LinkedInBot, Slackbot, ...) is not a reader.
		request = getattr(frappe.local, "request", None)
		if request is not None and visits.is_bot(request.headers.get("User-Agent")):
			return
		# Nor a guest whose browser said earlier today it is driven by a script.
		# A signed-in person is still counted: their opens are not guest counts.
		guest = frappe.session.user == "Guest"
		if guest and visits.is_automated():
			return

		visits.track("viewer", prototype=self.doc.name)
		found = visits.context()
		if guest and not found.get("visitor"):
			# No salt today (`sketch.salts`): a guest cannot be told apart, so is not counted.
			return
		# `user` is the session user, so a `public` row with no user is a guest
		# and one with a user is someone signed in who is not the owner.
		who = "owner" if self.is_owner else "public"
		events.record(events.VIEWER_OPEN, prototype=self.doc.name, detail=who, **found)

	def render_shell(self):
		"""Sketch's own page around the Prototype's iframe.

		It carries no Prototype source, so it needs no Runtime and no sandbox: everything in it is
		Sketch's code. The iframe loads this URL with ?frame=1, which `can_render` checks again.
		"""
		response = self.render_page(SHELL_HTML, self.shell_payload)
		if response.status_code == 200:
			self.count_open()
		return response

	def render_page(self, html: tuple[str, ...], payload):
		"""One of Sketch's own pages for this Prototype, as the frontend build wrote it, with its boot JSON (`payload`)."""
		document, broken = read_page(html, SHELL_SLOT)
		if broken:
			return self.build_response(broken, 500, dict(SHELL_HEADERS))

		email_invites.claim(self.doc.name, frappe.session.user)
		document = document.replace(TITLE, self.head_html(), 1)
		body = document.replace(SHELL_SLOT, to_json(payload()), 1)
		return self.build_response(body, 200, {**SHELL_HEADERS, **prototype.robots(self.doc)})

	def render_closed(self, status: int, owner: str = ""):
		"""Sketch's page for someone who cannot open this address: why, and what to do next.

		With no `owner` it reads the same whether the Prototype is private, shared with others, deleted or was
		never there, so it holds nothing about it: only who is asking. `owner` is the name a former commenter reads.
		"""
		headers = {**SHELL_HEADERS, **prototype.robots(None)}
		document, broken = read_page(CLOSED_HTML, CLOSED_SLOT)
		if broken:
			return self.build_response(broken, 500, headers)

		payload = self.closed_payload(owner)
		head = f"<title>{escape_html(payload['heading'])}</title>\n    {ICON_LINK}"
		body = document.replace(TITLE, head, 1).replace(CLOSED_SLOT, to_json(payload), 1)
		return self.build_response(body, status, headers)

	def closed_payload(self, owner: str) -> dict:
		"""The boot JSON of `render_closed` (frontend/src/closed/boot.ts). A signed-out visitor's holds nobody."""
		user = frappe.session.user
		if user == "Guest":
			return {
				"heading": "Sign in to open this prototype",
				"ask": "",
				"me": None,
				"offers_work_email": False,
				"csrf_token": "",
			}

		csrf_token = frappe.sessions.get_csrf_token()
		# A GET is never committed, and a token that is not saved fails the first write.
		frappe.db.commit()
		return {
			"heading": f"{owner} made this prototype private"
			if owner
			else "You weren't invited to this prototype",
			"ask": owner,
			"me": sharing.person(user),
			# Somebody GitHub names another work address for may have been invited at that one.
			"offers_work_email": not owner
			and (organisation.of(user) is None or bool(organisation.unproved(user))),
			"csrf_token": csrf_token,
		}

	def head_html(self) -> str:
		"""The <title>, the tab icon, and the Open Graph tags a link preview reads.

		A crawler runs no script, so boot.js setting the title is too late for
		it. The image is the light Thumbnail, and only on a public Prototype:
		the crawler is a Guest with no cookie, and gets 404 from any other picture.

		The frame carries these tags too, where the Prototype's own code can read
		them, so `og:url` never holds a link's secret. Without the secret the
		address opens nothing, so a link Prototype sends no `og:url` at all.
		"""
		author = frappe.db.get_value("User", self.doc.owner, "full_name") or self.username
		properties = {
			"og:type": "website",
			"og:site_name": "Sketch",
			"og:title": self.doc.title,
			"og:description": f"A prototype by {author}, built with frappe-ui on Sketch.",
		}
		if self.doc.access != access.LINK:
			properties["og:url"] = f"{prototype.site_url()}/u/{self.username}/{self.doc.slug}"
		image = self.preview_image_url()
		if image:
			properties.update(
				{
					"og:image": image,
					"og:image:width": str(THUMBNAIL_SIZE[0]),
					"og:image:height": str(THUMBNAIL_SIZE[1]),
					"og:image:alt": self.doc.title,
				}
			)

		tags = [
			f"<title>{escape_html(self.doc.title)}</title>",
			ICON_LINK,
			meta_tag("name", "description", properties["og:description"]),
			meta_tag("name", "twitter:card", "summary_large_image" if image else "summary"),
		]
		tags += [meta_tag("property", key, value) for key, value in properties.items()]
		return "\n    ".join(tags)

	def preview_image_url(self) -> str | None:
		"""The absolute URL of the light Thumbnail, or None when a crawler cannot read one."""
		if self.doc.access != access.PUBLIC or "light" not in thumbnails.meta(self.doc.name).get(
			"themes", []
		):
			return None

		path = thumbnail.url(self.username, self.doc.slug, "light", thumbnails.stamp(self.doc.name))
		return f"{prototype.site_url()}{path}"

	def is_live(self) -> bool:
		"""True when the shell reloads the frame as the agent writes: the owner, signed in.

		A reader who does not own the tree has nothing to wait for: no agent is
		writing to it. The shell polls `sketch.api.prototype_revision` with the
		session, and `shell_payload` reads the baseline `rev` for it.
		"""
		return self.is_owner and frappe.session.user != "Guest"

	def commenter(self) -> str:
		"""The username of a signed-in person who may comment here, else "".

		The owner, or anyone signed in who may see the Prototype. A Guest has
		nobody to sign the comment.
		"""
		if frappe.session.user == "Guest":
			return ""

		if not comments.can_see(self.doc.name, frappe.session.user):
			return ""

		return frappe.db.get_value("User", frappe.session.user, "username") or ""

	def offers_sign_in(self) -> bool:
		"""True when a signed-out visitor who can open it is shown "Sign in to comment"."""
		return frappe.session.user == "Guest" and sharing.can_view(self.doc.name, "Guest")

	def frame_payload(self) -> dict:
		"""The data slot (contract 4) of the shell's iframe and of `check`: the Prototype and nothing else.

		The frame runs the Prototype's code, which may be a stranger's (a fork), so it holds nothing
		that can act as anyone or say who is reading: no signature of any scope, no notes, no
		badges, no role and no revision. Everything that acts or shows a person's data lives in the
		shell (`shell_payload`), on Sketch's origin, behind the session.

		`chrome` is "shell" in the shell's frame, where the agent talks to the shell, and "off" for
		`check`, which shows the design alone.
		"""
		tree = outgoing.tree(self.doc.name)
		if not self.signed and not sharing.can_take(self.doc.name, frappe.session.user):
			tree = drawn_files.only(tree)
		authors, _shown = sharing.credited(self.doc.name, tree, sharing.read_adopted(tree))
		return {
			"files": tree,
			"name": self.doc.name,
			"title": self.doc.title,
			"slug": self.doc.slug,
			"pin": self.doc.pin,
			"authors": authors,
			# When each variant option first appeared, so a set shows them oldest first (sketch/variant_order.py).
			"variant_seen": variant_order.first_seen(self.doc.name),
			"theme": url_theme(),
			"chrome": "off" if self.mode == "check" else "shell",
			# Whether the agent is still at work (sketch/build_state.py): a Prototype that does not open
			# paints "building" instead of its errors. A fact about the Prototype, the same for every
			# reader. `check` is the agent itself asking, so it always sees the settled screen.
			"building": self.mode != "check" and build_state.building(self.doc.name),
		}

	def talk_payload(self, role: str) -> dict:
		"""What the shell and the canvas need for this reader's comments and notes.

		`annotations` are the owner's own notes and tweaks, or an invited editor's own; nobody
		else gets any (sketch/annotations.py). The two never mix (decision 29).
		"""
		name, user = self.doc.name, frappe.session.user
		commenter = self.commenter()
		notes, epoch = None, 0
		if commenter and role == "editor":
			notes, epoch = annotations.read(name, editor=user), annotations.epoch(name, user)
		elif self.is_live():
			notes, epoch = annotations.read(name), annotations.epoch(name)

		return {
			"comments_open": comments.open_count(name) if commenter else 0,
			"badges": badges.page(name, user) if commenter else None,
			"annotations": notes,
			"annotations_epoch": epoch,
		}

	def map_payload(self) -> dict:
		"""The map page's boot JSON: whose Prototype it is, where its files are, and whether a recording is on its way.

		The map itself is fetched (`sketch/map_file.py`): a recording that finishes while the page is
		open is then read the same way as the one that was there.
		"""
		signed_in = frappe.session.user != "Guest"
		role = sharing.role_of(self.doc.name, frappe.session.user)
		payload = {
			"name": self.doc.name,
			"title": self.doc.title,
			"slug": self.doc.slug,
			"owner_username": self.username,
			"pin": self.doc.pin,
			"role": role,
			"me": sharing.person(frappe.session.user) if signed_in else None,
			"address": prototype.address(self.username, self.doc),
			"sign_in": self.offers_sign_in(),
			**self.talk_payload(role),
			"base": map_file.base(self.username, self.doc.slug),
			"map": maps.opened(self.doc.name, may_refresh=map_file.may_refresh(self.doc.name)),
			"prototype_theme": prototype_theme.read(frappe.session.user) if signed_in else None,
			"csrf_token": frappe.sessions.get_csrf_token() if signed_in else "",
		}
		if signed_in:
			# A GET is never committed, and a token that is not saved fails the first write.
			frappe.db.commit()
		return payload

	def shell_payload(self) -> dict:
		"""The shell's boot JSON: who is reading and what their chrome needs. Never the tree.

		The shell is Sketch's page on Sketch's origin, so it holds the reader's session and the
		CSRF token its writes send. The owner's poller reads `rev` as its baseline and asks
		`sketch.api.prototype_revision` with the session from then on. It is read here rather than
		at the first poll: the first poll lands about two seconds after the page loads, a write
		inside that window used to become the baseline, and that window is exactly when the agent
		writes.
		"""
		role = sharing.role_of(self.doc.name, frappe.session.user)
		signed_in = frappe.session.user != "Guest"
		live = self.is_live()
		talk = self.talk_payload(role)
		csrf_token = frappe.sessions.get_csrf_token() if signed_in else ""
		if signed_in:
			# A GET is never committed, and a token that is not saved fails the first write.
			frappe.db.commit()

		return {
			"name": self.doc.name,
			"title": self.doc.title,
			"slug": self.doc.slug,
			# A Page's owner shares it from the page itself (runtime/shell/ShareButton.vue).
			"is_page": bool(self.doc.is_page),
			"owner_username": self.username,
			"role": role,
			"me": sharing.person(frappe.session.user) if signed_in else None,
			# The address that opens it for the people it is shared with, secret and all. The shell puts
			# it in the address bar, so what an owner or an editor copies from there works too.
			"address": prototype.address(self.username, self.doc),
			"sign_in": self.offers_sign_in(),
			**talk,
			"rev": prototype_files.revision(self.doc.name) if live else "",
			# The build state at load (sketch/build_state.py). The owner's poller keeps it current; a
			# visitor keeps this one.
			"building": build_state.building(self.doc.name),
			"csrf_token": csrf_token,
			# The theme this person's prototypes open in (`sketch.prototype_theme`), apart from Sketch's own UI theme. The
			# shell hands it to the frame in its URL, and saves the Prototype's own switch over the session. A Guest
			# keeps theirs for the visit, in the shell.
			"prototype_theme": prototype_theme.read(frappe.session.user) if signed_in else None,
			"frame_src": f"/u/{self.username}/{self.doc.slug}?frame=1",
			# The owner's one-time notice that a retired Runtime moved this Prototype (viewer_api.dismiss_moved_notice).
			"moved": {"from": self.doc.moved_from_pin, "to": self.doc.pin}
			if role == "owner" and signed_in and self.doc.moved_from_pin
			else None,
		}


def meta_tag(attribute: str, key: str, content: str) -> str:
	"""One <meta> tag, with the content escaped for an attribute value."""
	return f'<meta {attribute}="{key}" content="{escape_html(content)}" />'


def missing_runtime_html(pin: str) -> str:
	"""The readable 500 body for a Pin with no folder on disk (spec 5.12)."""
	return _error_html(
		"Runtime not found",
		f"This prototype is pinned to Runtime {escape_html(pin or '(empty)')}, "
		"which is not built on this server.",
		"Build the Runtime, or repin the prototype to a version that is on disk.",
	)


def bad_slot_html(pin: str, count: int) -> str:
	"""The readable 500 body for a Runtime document with a broken data slot."""
	return _error_html(
		"Runtime data slot is broken",
		f"viewer.html for Runtime {escape_html(pin or '(empty)')} holds the "
		f"data slot {count} times. It must hold it once.",
		"Rebuild the Runtime.",
	)


def read_page(parts: tuple, slot: str) -> tuple[str, str]:
	"""A page the frontend build wrote, and "". Or "", and the readable 500 body that says what is wrong with it."""
	path = frappe.get_app_path("sketch", *parts)
	if not os.path.isfile(path):
		return "", missing_page_html(parts[-1])

	with open(path, encoding="utf-8") as handle:
		document = handle.read()

	count = document.count(slot)
	return (document, "") if count == 1 else ("", bad_page_html(parts[-1], count))


def missing_page_html(name: str) -> str:
	"""The readable 500 body when the frontend build has not written a page."""
	return _error_html(
		"Viewer page not built",
		f"{name} is not built on this server.",
		"Build the frontend.",
	)


def bad_page_html(name: str, count: int) -> str:
	"""The readable 500 body for a page with a broken boot slot."""
	return _error_html(
		"Viewer page slot is broken",
		f"{name} holds its data slot {count} times. It must hold it once.",
		"Rebuild the frontend.",
	)


def first_name_of(owner: str) -> str:
	"""What the made-private page calls the owner."""
	name = (frappe.db.get_value("User", owner, "full_name") or "").split()
	return name[0] if name else sharing.username_of(owner) or "The owner"


def _error_html(title: str, detail: str, action: str = "") -> str:
	"""A plain page a person can read. No Runtime, so no Runtime assets."""
	note = f"<p style='margin:0;color:#666'>{action}</p>" if action else ""
	return (
		"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
		"<meta name='viewport' content='width=device-width, initial-scale=1'>"
		f"<title>{title}</title>{ICON_LINK}</head>"
		'<body style="margin:0;padding:2rem;font:14px/1.6 ui-sans-serif,system-ui,sans-serif">'
		f"<h1 style='font-size:1rem;margin:0 0 .5rem'>{title}</h1>"
		f"<p style='margin:0 0 .5rem'>{detail}</p>"
		f"{note}"
		"</body></html>"
	)
