<script setup lang="ts">
// A key drawn as a key: a small raised box. It has two looks, picked by the surface it sits on, not by the theme:
// light (the elevated surface in the light theme, white) and dark (the same surface in the dark theme). With no
// `look` it follows the theme, as the pill does. The dark look is the theme's own tokens resolved under the dark theme
// (frappe-ui only defines [data-theme="dark"], so the light look reaches for the light ramp directly: white, gray-700,
// which are surface-elevation-2 and ink-gray-6 in the light theme). The letter is centred by the box itself: the UA's monospace and the pill's letter-spacing both pushed it off, and a 12px line in the 18px box keeps it on whole pixels.
defineProps<{ combo: string; look?: 'light' | 'dark' }>()
</script>

<template>
	<kbd
		:data-theme="look"
		data-slot="keyboard-shortcut"
		class="inline-flex size-[18px] shrink-0 items-center justify-center rounded-[4px] font-sans text-[11px] font-medium tracking-normal shadow-sm"
		:class="look === 'light' ? 'bg-white text-gray-700' : 'bg-surface-elevation-2 text-ink-gray-6'"
	>
		<span class="block h-3 leading-3">{{ combo }}</span>
	</kbd>
</template>
