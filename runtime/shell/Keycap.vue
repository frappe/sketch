<script setup lang="ts">
// A key drawn as a key: a small rounded box around frappe-ui's KeyboardShortcut. `dark` is for a dark surface (a tooltip),
// where the box is a translucent white and the letter light.
import { KeyboardShortcut } from 'frappe-ui'

defineProps<{ combo: string; dark?: boolean }>()
</script>

<template>
	<KeyboardShortcut
		bg
		:combo="combo"
		class="[&_kbd]:!inline-flex [&_kbd]:!items-center [&_kbd]:!justify-center [&_kbd]:!leading-none [&_kbd]:!h-[18px] [&_kbd]:!min-w-[18px] [&_kbd]:!rounded-[4px] [&_kbd]:!px-1 [&_kbd]:!text-[11px]"
		:class="dark ? '[&_kbd]:!bg-white-overlay-100 [&_kbd]:!text-white' : '[&_kbd]:!bg-surface-gray-2 [&_kbd]:!text-ink-gray-6 [&_kbd]:border [&_kbd]:border-outline-gray-2'"
	/>
</template>
