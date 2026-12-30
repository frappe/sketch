# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sizes made up by hand: what `check` says about them. That the runtime draws every step it names is measured in `test_looks`."""

import time
from unittest import TestCase

from sketch import custom_sizes


class TestCustomSizes(TestCase):
	def test_each_size_is_named_with_the_step_to_use(self):
		source = '<p class="max-w-[60rem] rounded-[10px] text-[13px] lg:w-[21rem] mt-[7px]" />'
		self.assertEqual(
			dict(custom_sizes.swap(m) for m in custom_sizes.SIZE.finditer(source)),
			{
				"max-w-[60rem]": "max-w-4xl",
				"rounded-[10px]": "rounded-5",
				"text-[13px]": "text-sm",
				"lg:w-[21rem]": "w-84",
				"mt-[7px]": "mt-1.5",
			},
		)

	def test_text_over_18px_comes_down_to_it(self):
		self.assertEqual(custom_sizes.nearest("text", 56), "2xl")

	def test_a_hairline_and_a_pill_keep_their_look(self):
		for written, step in (("w-[1px]", "w-px"), ("h-[0.0625rem]", "h-px"), ("rounded-[999px]", "rounded-full"), ("rounded-t-[9999px]", "rounded-t-full")):
			with self.subTest(written=written):
				self.assertEqual(custom_sizes.swap(custom_sizes.SIZE.search(written)), (written, step))

	def test_a_width_with_a_step_of_its_own_keeps_its_size(self):
		for px, step in ((384, "sm"), (400, "100"), (480, "120"), (470, "md")):
			with self.subTest(px=px):
				self.assertEqual(custom_sizes.nearest("max-w", px), step)

	def test_a_size_far_from_every_step_is_left_alone(self):
		source = "max-w-[1800px] max-w-[90rem] w-[540px] rounded-[28px] text-[8px] h-[0.5px] max-w-[" + "9" * 400 + "px]"
		self.assertEqual([m for m in map(custom_sizes.swap, custom_sizes.SIZE.finditer(source)) if m], [])

	def test_what_has_no_step_is_left_alone(self):
		source = "max-md:text-[16px] rounded-[2px] grid-cols-[1fr_20rem] min-h-[60rem] w-[40%] pb-[env(safe-area-inset-bottom)]"
		self.assertEqual([m for m in map(custom_sizes.swap, custom_sizes.SIZE.finditer(source)) if m], [])

	def test_one_line_is_reported_for_a_file(self):
		tree = {"src/pages/Home.vue": '<p class="p-[9px] m-[9px]" />', "src/data.ts": "const css = 'p-[9px]'"}
		(line,) = custom_sizes.looks(tree)
		self.assertEqual(line["route"], "src/pages/Home.vue")
		self.assertIn("`p-[9px]`", line["message"])

	def test_the_files_left_out_are_counted(self):
		tree = {f"src/{name}.vue": '<p class="p-[9px]" />' for name in "abcde"}
		lines = custom_sizes.looks(tree)
		self.assertEqual([line["route"] for line in lines], ["src/a.vue", "src/b.vue", "src/c.vue", "src/d.vue"])
		self.assertIn("2 more file(s)", lines[-1]["message"])

	def test_a_size_is_found_wherever_a_class_starts(self):
		source = "md:hover:p-[9px] [&>p]:p-[9px] !p-[9px] md:!p-[9px] card.p-[9px] -p-[9px] group-p-[9px]"
		self.assertEqual(
			[m[0] for m in custom_sizes.SIZE.finditer(source)],
			["md:hover:p-[9px]", "p-[9px]", "!p-[9px]", "md:!p-[9px]", "p-[9px]"],
		)

	def test_a_file_of_a_megabyte_is_read_in_a_moment(self):
		"""Anyone can write such a file and check it. Each of these once took time with the square of its length, or could."""
		for piece in ("a:", "a", "a-", "a:!", "]:", "w-[1", "rounded-", "p-[9px] "):
			with self.subTest(piece=piece):
				self.assert_quick(piece * (1_000_000 // len(piece)))
		self.assert_quick("w-[" + "1" * 1_000_000)

	def assert_quick(self, source: str):
		start = time.perf_counter()
		custom_sizes.looks({"src/App.vue": source})
		self.assertLess(time.perf_counter() - start, 5)
