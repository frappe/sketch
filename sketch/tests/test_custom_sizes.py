# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Sizes made up by hand: what `check` says about them, and that every step it names is one the runtime draws."""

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

	def test_what_has_no_step_is_left_alone(self):
		source = "max-md:text-[16px] rounded-[2px] grid-cols-[1fr_20rem] min-h-[60rem] w-[40%] pb-[env(safe-area-inset-bottom)]"
		self.assertEqual([m for m in map(custom_sizes.swap, custom_sizes.SIZE.finditer(source)) if m], [])

	def test_one_line_is_reported_for_a_file(self):
		tree = {"src/pages/Home.vue": '<p class="p-[9px] m-[9px]" />', "src/data.ts": "const css = 'p-[9px]'"}
		(line,) = custom_sizes.looks(tree)
		self.assertEqual(line["route"], "src/pages/Home.vue")
		self.assertIn("`p-[9px]`", line["message"])
