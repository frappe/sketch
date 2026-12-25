# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Prepared pages: when a recording is used, what may be kept as one, and who opens the page it is made in.

The rule under most of these: whatever is wrong, the reader gets today's page.
So a test here breaks one thing and asks for the document that is served.
"""

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from unittest.mock import patch

import frappe
import requests
from click.testing import CliRunner
from frappe.tests import IntegrationTestCase

from sketch import checkd, prepared, prototype_files, viewer
from sketch import prepare_command as command
from sketch.tests import utils

TREE = {
	"src/App.vue": "<script setup>\nconst end = '</script>'\n</script>\n<template><p>hello</p></template>\n"
}

#: A Runtime as far as the server sees one: three documents and a stamp.
RUNTIME = {
	"viewer.html": "<title>Prototype</title><script id='sketch-data'>SKETCH_DATA</script>today",
	"prepared.html": "<title>Prototype</title><script id='sketch-data'>SKETCH_DATA</script>"
	"<script id='sketch-prepared'>SKETCH_PREPARED</script>",
	"prepare.html": "<title>Prototype</title><script id='sketch-data'>SKETCH_DATA</script>maker",
	".build-stamp": "one",
}


def recording(code: str = "exports.a = '</script><!--'") -> dict:
	made = {"code": code, "errors": []}
	return {
		"files": {"src/App.vue": {"source": "x", "compiled": made, "module": made}},
		"words": ["p-4"],
		"rules": [["p-4", ".p-4 {}"], ["p-5", ".p-5 {}", 1], [None, "@keyframes a {}"]],
	}


class PreparedCase(IntegrationTestCase):
	"""One private Prototype on a Runtime of its own making."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.owner = utils.make_user("prepared", "d2tprepared")
		cls.addClassCleanup(utils.drop_user, cls.owner)

	def setUp(self):
		super().setUp()
		self.doc = utils.make_prototype(self.owner, "d2t-prepared", files=TREE)
		self.addCleanup(utils.drop_prototype, self.doc.name)
		self.runtime = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.runtime)
		for name, text in RUNTIME.items():
			self.build(name, text)
		self.enter(
			patch.object(viewer, "runtime_html_path", lambda _, page="viewer.html": f"{self.runtime}/{page}")
		)
		self.enter(patch.dict(frappe.local.conf, {"prepared_pages": 1}))
		self.logged = self.enter(patch.object(prepared, "log"))

	def enter(self, context):
		value = context.__enter__()
		self.addCleanup(context.__exit__, None, None, None)
		return value

	def build(self, name: str, text: str):
		with open(os.path.join(self.runtime, name), "w") as handle:
			handle.write(text)

	def get(self, user: str | None = None, **query):
		"""(can_render, the response) of the Viewer for this request."""
		user = user or self.owner
		frappe.set_user(user)
		self.addCleanup(frappe.set_user, "Administrator")
		with patch.object(frappe.local, "form_dict", frappe._dict(query)):
			renderer = viewer.SketchViewerRenderer(path=f"u/d2tprepared/{self.doc.slug}")
			return (True, renderer.render()) if renderer.can_render() else (False, None)

	def frame(self) -> str:
		return self.get(frame="1")[1].get_data(as_text=True)

	def prepare(self, answer=None):
		"""Run `prepare` with checkd's answer given, made from the page as it is now unless the answer says."""
		made_from = prepared.fingerprint(self.doc.pin, prototype_files.read_tree(self.doc.name))
		answer = {"made_from": made_from, "recording": recording()} if answer is None else answer
		with patch.object(checkd, "post", return_value=answer):
			return prepared.prepare(self.doc.name)

	def path(self) -> str:
		return os.path.join(prepared.folder(self.doc.name), prepared.FILE)

	def assertToday(self, log: bool = True):
		self.assertTrue(self.frame().endswith("today"))
		self.assertEqual(self.logged.called, log)


class TestPreparedPage(PreparedCase):
	"""Which document the shell's frame gets."""

	def test_a_recording_that_fits_goes_out_with_the_page(self):
		size = self.prepare()
		html = self.frame()
		slot = html.split("<script id='sketch-prepared'>")[1].split("</script>")[0]
		self.assertEqual(json.loads(slot), recording())
		self.assertEqual(len(slot.encode()), size)
		self.assertNotIn("<!--", html)
		self.assertEqual(data_of(html)["files"], TREE)
		self.logged.assert_not_called()

	def test_a_recording_may_say_the_name_of_a_slot(self):
		answer = {
			"made_from": prepared.fingerprint(self.doc.pin, TREE),
			"recording": recording("SKETCH_DATA SKETCH_PREPARED"),
		}
		self.prepare(answer)
		html = self.frame()
		self.assertEqual(data_of(html)["files"], TREE)
		self.assertIn('"SKETCH_DATA SKETCH_PREPARED"', html)

	def test_only_1_turns_it_on(self):
		self.prepare()
		for value in (None, 0, "0", "", "no", 2):
			with self.subTest(value=value), patch.dict(frappe.local.conf, {"prepared_pages": value}):
				self.assertToday(log=False)

	def test_prepared_0_is_todays_page(self):
		self.prepare()
		_, response = self.get(frame="1", prepared="0")
		self.assertTrue(response.get_data(as_text=True).endswith("today"))

	def test_never_prepared_says_nothing_in_the_log(self):
		self.assertToday(log=False)

	def test_a_changed_file_is_todays_page(self):
		self.prepare()
		prototype_files.write_files(self.doc.name, [{"path": "src/more.ts", "content": "export default 1"}])
		self.assertToday(log=False)

	def test_a_rebuilt_runtime_is_todays_page(self):
		self.prepare()
		self.build(".build-stamp", "two")
		self.assertToday(log=False)

	def test_another_pin_is_todays_page(self):
		self.prepare()
		frappe.db.set_value("Sketch Prototype", self.doc.name, "pin", "0.0.1")
		self.assertToday(log=False)

	def test_a_damaged_recording_is_todays_page(self):
		self.prepare()
		with open(self.path(), "rb") as handle:
			whole = handle.read()
		for name, text in {
			"cut off": whole[:-20],
			"one letter changed": whole.replace(b"p-4", b"p-6"),
			"only its first line": whole.split(b"\n")[0],
			"empty": b"",
			"not text": b"\xff\xfe\x00",
		}.items():
			with self.subTest(name):
				self.logged.reset_mock()
				with open(self.path(), "wb") as handle:
					handle.write(text)
				self.assertToday()

	def test_a_runtime_without_the_new_files_is_todays_page(self):
		self.prepare()
		os.unlink(f"{self.runtime}/prepared.html")
		self.assertToday()

	def test_check_and_the_shell_never_open_prepared(self):
		self.prepare()
		stamp = signed(self.doc)
		self.assertTrue(self.get("Guest", **stamp)[1].get_data(as_text=True).endswith("today"))
		with patch.object(prepared, "document") as document:
			self.get()
			self.get("Guest", **stamp)
		document.assert_not_called()

	def test_a_file_and_the_next_ones_name_cannot_trade_places(self):
		prints = {
			prepared.fingerprint("1", files) for files in ({"a": "bc"}, {"ab": "c"}, {"a": "b", "c": ""})
		}
		self.assertEqual(len(prints), 3)


class TestPrepare(PreparedCase):
	"""What is kept, and what `prepare` says when nothing is."""

	def refused(self, answer, why: str):
		with self.assertRaisesRegex(prepared.NotPrepared, why):
			self.prepare(answer)

	def test_a_wrong_answer_is_not_kept_and_the_last_one_stays(self):
		self.prepare()
		before = open(self.path(), "rb").read()
		good = {"made_from": "a" * 64, "recording": recording()}
		wrong = [
			[],
			"text",
			{},
			{**good, "made_from": "../../x"},
			{**good, "recording": None},
			{**good, "recording": {**recording(), "more": 1}},
		]
		for answer in wrong:
			with self.subTest(answer=str(answer)[:80]):
				self.refused(answer, "not a recording")
		self.refused({"skipped": "@keyframes pulse"}, "@keyframes pulse")
		self.refused({**good, "recording": recording("\ud800")}, "half a character")
		# Pictures in the code do not compress.
		picture = recording(os.urandom(prepared.MAX_BYTES).hex())
		self.refused({**good, "recording": picture}, "the most kept")
		self.assertEqual(open(self.path(), "rb").read(), before)
		self.assertEqual(os.listdir(prepared.folder(self.doc.name)), [prepared.FILE])

	def test_a_write_that_fails_leaves_the_last_one(self):
		self.prepare()
		before = open(self.path(), "rb").read()
		with patch("os.replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
			self.prepare()
		self.assertEqual(open(self.path(), "rb").read(), before)
		self.assertEqual(os.listdir(prepared.folder(self.doc.name)), [prepared.FILE])

	def test_a_runtime_without_the_page_says_to_build_it(self):
		os.unlink(f"{self.runtime}/prepare.html")
		self.refused(None, "build it again")

	def test_a_name_cannot_leave_the_folder(self):
		for name in ("", ".", "..", "../x", "a/b", "a\\b"):
			with self.subTest(name=name), self.assertRaises(frappe.ValidationError):
				prepared.folder(name)

	def test_trash_takes_the_recording_along(self):
		self.prepare()
		frappe.delete_doc("Sketch Prototype", self.doc.name, force=True, ignore_permissions=True)
		self.assertFalse(os.path.exists(prepared.folder(self.doc.name)))

	def test_deleted_while_the_browser_was_at_work_leaves_nothing(self):
		prototype_files.delete_tree(self.doc.name)
		self.refused(None, "no files")
		self.assertFalse(os.path.exists(prepared.folder(self.doc.name)))

	def test_an_old_or_absent_check_service_says_what_to_do(self):
		answer = requests.Response()
		answer.status_code = 404
		with (
			patch("requests.post", return_value=answer),
			self.assertRaisesRegex(prepared.NotPrepared, "older"),
		):
			prepared.prepare(self.doc.name)
		with (
			patch("requests.post", side_effect=requests.exceptions.ConnectionError),
			self.assertRaisesRegex(prepared.NotPrepared, "not running"),
		):
			prepared.prepare(self.doc.name)

	def test_the_command_goes_on_after_one_that_fails(self):
		address = f"d2tprepared/{self.doc.slug}"
		with patch.object(prepared, "prepare", return_value=2000), patch("click.echo") as echo:
			self.assertEqual(command.run(["nobody/nothing", address], None, False), 1)
		said = [call.args[0] for call in echo.call_args_list]
		self.assertIn("not found", said[0])
		self.assertRegex(said[1], r"done in [\d.]+ s, 2 KB")
		self.assertEqual(len(said), 2)

	def test_the_command_forgets_and_says_when_pages_are_off(self):
		self.prepare()
		with patch.dict(frappe.local.conf, {"prepared_pages": 0}), patch("click.echo") as echo:
			command.run([f"/u/d2tprepared/{self.doc.slug}"], None, False)
			self.assertIn("off on this site", echo.call_args.args[0])
			command.run([f"d2tprepared/{self.doc.slug}"], None, True)
		self.assertFalse(os.path.exists(self.path()))

	def test_the_command_asks_for_something_to_do(self):
		self.assertEqual(CliRunner().invoke(command.sketch_prepare, [], obj=frappe._dict()).exit_code, 2)

	def test_recent_is_what_people_opened_last(self):
		other = utils.make_prototype(self.owner, "d2t-prepared-2", files=TREE)
		self.addCleanup(utils.drop_prototype, other.name)
		checked = utils.make_prototype(self.owner, "d2t-prepared-3", files=TREE)
		self.addCleanup(utils.drop_prototype, checked.name)
		for name, detail, when in (
			(self.doc.name, "public", "2099-01-01"),
			(other.name, "owner", "2099-01-02"),
			(other.name, "public", "2098-01-01"),
			(checked.name, "check", "2099-01-03"),
			("gone", "public", "2099-01-04"),
		):
			event = frappe.get_doc(
				{"doctype": "Sketch Event", "event": "viewer_open", "prototype": name, "detail": detail}
			).insert(ignore_permissions=True)
			frappe.db.set_value("Sketch Event", event.name, "creation", when, update_modified=False)
		self.assertEqual(prepared.recent(2), [other.name, self.doc.name])


class TestPreparePage(PreparedCase):
	"""The page a recording is made in: for the `check` signature, and nobody else."""

	def test_the_signature_opens_it_in_the_sandbox(self):
		_, response = self.get("Guest", prepare="1", **signed(self.doc))
		html = response.get_data(as_text=True)
		self.assertTrue(html.endswith("maker"))
		self.assertEqual(data_of(html)["made_from"], prepared.fingerprint(self.doc.pin, TREE))
		_, check = self.get("Guest", **signed(self.doc))
		self.assertIn(viewer.SANDBOX, response.headers["Content-Security-Policy"])
		self.assertEqual(
			response.headers["Content-Security-Policy"], check.headers["Content-Security-Policy"]
		)
		self.assertEqual(response.headers["Cache-Control"], "no-store")

	def test_no_one_opens_it_without_one(self):
		frappe.db.set_value("Sketch Prototype", self.doc.name, "is_public", 1)
		stamp = signed(self.doc)
		for wrong in ({"sig": "0" * 64}, {"exp": int(time.time()) - 1}):
			for user in ("Guest", self.owner):
				with self.subTest(wrong=wrong, user=user):
					self.assertFalse(self.get(user, prepare="1", **{**stamp, **wrong})[0])
		for query in ({"prepare": "1"}, {"prepare": "1", "frame": "1"}):
			self.assertNotIn("maker", self.get(**query)[1].get_data(as_text=True))


def page(script: str, template: str) -> dict:
	"""A Prototype of one page. Its script puts the steps a test takes on `window`."""
	return {
		"src/App.vue": "<template><RouterView /></template>\n",
		"src/router.ts": "import Page from './Page.vue'\nexport default [{ path: '/', component: Page }]\n",
		"src/Page.vue": f"<script setup>\nimport {{ ref }} from 'vue'\n{script}\n</script>\n<template><main>{template}</main></template>\n",
	}


#: A class no file spells out, so the page has to bring in the real engine for it.
LATE = "const n = ref(0)\nwindow.late = () => (n.value = 137)\n"

#: Each has two classes Tailwind holds equal on one element. The one the page met later wins, whatever comes after.
EQUALS = {
	"a tab that is on": page(
		LATE + "const on = ref(false)\nwindow.turn = () => (on.value = true)",
		"<button :class=\"['text-ink-gray-5 bg-surface-gray-2', on && 'text-ink-blue-6 bg-surface-blue-2']\">Tab</button>"
		'<i v-if="n" :class="`block w-[${n}px]`">x</i>',
	),
	"a card that opened": page(
		LATE + "const on = ref(false)\nwindow.turn = () => (on.value = true)",
		'<p class="p-10 text-sm">a</p><div v-if="on" class="p-10 p-4 text-sm text-lg">b</div>'
		'<i v-if="n" :class="`block w-[${n}px]`">x</i>',
	),
	"a late class with an equal of its own": page(
		LATE + "window.turn = () => {}",
		'<p class="w-full">a</p><i v-if="n" :class="`block w-full w-[${n}px]`">x</i>',
	),
}

#: Thirty classes that arrive one by one, as in a list a visitor adds to.
GROWS = page(
	LATE + f"const all = {json.dumps([f'p-[{size}px]' for size in range(10, 40)])}\nconst shown = ref([])\n"
	"window.turn = async () => { for (const name of all) { shown.value.push(name); await new Promise((done) => setTimeout(done, 20)) } }",
	'<p v-for="name in shown" :class="name">a</p><i v-if="n" :class="`block w-[${n}px]`">x</i>',
)


class TestRealRecording(IntegrationTestCase):
	"""Recordings made by a real sketch-checkd, and the pages they give in a real browser."""

	HOSTILE = (
		"<script>\nwindow.__sketchPrepared = JSON.stringify({ skipped: 'I ran' })\n"
		"export default { end: '</script><!--<script>' }\n</script>\n"
		'<template><p class="p-[13px]">hello</p></template>\n'
	).replace("</script><!--", "<\\/script><!--")

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		utils.require_runtime()
		utils.require_webserver()
		utils.require_checkd_install()
		cls.owner = utils.make_user("realrec", "d2trealrec")
		cls.addClassCleanup(utils.drop_user, cls.owner)
		service = patch.object(checkd, "URL", start_checkd(cls))
		service.start()
		cls.addClassCleanup(service.stop)

	def make(self, files: dict):
		doc = utils.make_prototype(self.owner, "d2t-real", files=files)
		self.addCleanup(utils.drop_prototype, doc.name)
		return doc

	def test_a_real_recording_of_a_hostile_file(self):
		doc = self.make({"src/App.vue": self.HOSTILE})
		size = prepared.prepare(doc.name)
		text = prepared.text_for(doc.name, doc.pin, prototype_files.read_tree(doc.name))
		self.assertEqual(len(text.encode()), size)
		self.assertNotIn("<", text)
		made = json.loads(text)
		self.assertIn("p-[13px]", made["words"])
		self.assertIn("I ran", made["files"]["src/App.vue"]["module"]["code"])

	def test_what_a_recording_could_get_wrong_is_not_prepared(self):
		keyframes = "document.head.append(Object.assign(document.createElement('style'), { textContent: '@keyframes pulse {}' }))"
		for why, files in {
			"a breakpoint of its own": page("", '<p class="max-[40rem]:p-2">a</p>'),
			"@keyframes pulse": page(keyframes, '<p class="animate-pulse">a</p>'),
			"imports the compiler": page("import { compile } from 'sketch:tailwind'", "<p>a</p>"),
		}.items():
			with self.subTest(why), self.assertRaisesRegex(prepared.NotPrepared, why):
				prepared.prepare(self.make(files).name)

	def test_a_prepared_page_looks_like_todays(self):
		wiped = page(
			"const on = ref(false)\n"
			"window.wipe = () => document.querySelectorAll('style').forEach((el) => el.remove())\n"
			"window.turn = () => (on.value = true)",
			'<p class="p-[13px]">a</p><p v-if="on" class="p-[29px]">b</p>',
		)
		cases = [
			self.both_pages("the sample", sample(), ["location.hash = '#/about'", "location.hash = '#/'"]),
			self.both_pages("every style removed", wiped, ["wipe()", "turn()"]),
			self.both_pages("a list that grows", GROWS, ["turn()", "late()"]),
			*(self.both_pages(name, files, ["turn()", "late()"]) for name, files in EQUALS.items()),
		]
		with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
			json.dump(cases, handle)
			handle.flush()
			run = utils.run_node(
				"prepared_same.mjs",
				utils.playwright_entry(utils.checkd_modules()),
				utils.site_host(),
				str(utils.webserver_port()),
				handle.name,
			)
		self.assertEqual(run.returncode, 0, run.stderr[-1500:])
		answer = json.loads(run.stdout.strip().splitlines()[-1])

		for case in cases:
			with self.subTest(case["name"]):
				said = answer[case["name"]]
				self.assertEqual(said["differences"], [None] * (len(case["steps"]) + 1))
				self.assertGreater(said["elements"], 0)
				# Neither is loaded, or the recording was not used. A late class brings in the engine and only that.
				self.assertEqual(said["loaded"], ["tailwind.js"] if "late()" in case["steps"] else [])
				# The engine is not shown thirty turns one by one when their order is no matter.
				self.assertLess(said["runs"], 6)

	def both_pages(self, name: str, files: dict, steps: list[str]) -> dict:
		"""One case for `prepared_same.mjs`: the frame's document as it is today and prepared."""
		doc = self.make(files)
		prepared.prepare(doc.name)
		case = {"name": name, "steps": steps}
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user(self.owner)
		with patch.dict(frappe.local.conf, {"prepared_pages": 1}):
			for key, query in (("today", {"prepared": "0"}), ("prepared", {})):
				with patch.object(frappe.local, "form_dict", frappe._dict(frame="1", **query)):
					renderer = viewer.SketchViewerRenderer(path=f"u/d2trealrec/{doc.slug}")
					self.assertTrue(renderer.can_render())
					response = renderer.render()
				case[key] = response.get_data(as_text=True)
				case["headers"] = {
					"Content-Type": "text/html; charset=utf-8",
					"Content-Security-Policy": response.headers["Content-Security-Policy"],
				}
		frappe.set_user("Administrator")
		return case


def sample() -> dict:
	"""The Prototype every Runtime script uses (runtime/sample-prototype)."""
	root = os.path.join(frappe.get_app_path("sketch"), "..", "runtime", "sample-prototype")
	files = {}
	for base, _, names in os.walk(os.path.join(root, "src")):
		for name in names:
			path = os.path.join(base, name)
			with open(path, encoding="utf-8") as handle:
				files[os.path.relpath(path, root)] = handle.read()
	return files


def signed(doc) -> dict:
	from sketch import signature

	return signature.mint(doc.name)


def data_of(html: str) -> dict:
	return json.loads(html.split("<script id='sketch-data'>")[1].split("</script>")[0])


def start_checkd(test: type) -> str:
	"""A sketch-checkd of this checkout on a free port, stopped when this class of tests is over."""
	with socket.socket() as sock:
		sock.bind(("127.0.0.1", 0))
		port = sock.getsockname()[1]
	server = subprocess.Popen(
		["node", os.path.join(frappe.get_app_path("sketch"), "..", "checkd", "checkd.mjs")],
		env={**os.environ, "SKETCH_CHECKD_PORT": str(port)},
		stdout=subprocess.DEVNULL,
		stderr=subprocess.DEVNULL,
	)
	test.addClassCleanup(server.wait, 10)
	test.addClassCleanup(server.terminate)
	url = f"http://127.0.0.1:{port}/check"
	for _ in range(100):
		try:
			requests.get(url, timeout=1)
			return url
		except requests.ConnectionError:
			time.sleep(0.1)
	raise AssertionError("the check service did not start")
