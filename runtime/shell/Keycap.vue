<script setup lang="ts">
// A key drawn as a key: a small raised box around frappe-ui's KeyboardShortcut. On a light surface (the pill) it is the
// elevated surface, white in the light theme. `tooltip` and `toast` are the inverse surfaces (surface-gray-10 and
// surface-gray-8): the key is one step lighter than the one it sits on, in that surface's own ink.
import { KeyboardShortcut } from 'frappe-ui'

defineProps<{ combo: string; on?: 'tooltip' | 'toast' }>()
</script>

<template>
	<KeyboardShortcut
		bg
		:combo="combo"
		class="[&_kbd]:!inline-flex [&_kbd]:!items-center [&_kbd]:!justify-center [&_kbd]:!leading-none [&_kbd]:!h-[18px] [&_kbd]:!min-w-[18px] [&_kbd]:!rounded-[4px] [&_kbd]:!px-1 [&_kbd]:!text-[11px] [&_kbd]:shadow-sm"
		:class="
			on === 'tooltip'
				? '[&_kbd]:!bg-surface-gray-9 [&_kbd]:!text-ink-base'
				: on === 'toast'
					? '[&_kbd]:!bg-surface-gray-7 [&_kbd]:!text-ink-base'
					: '[&_kbd]:!bg-surface-elevation-2 [&_kbd]:!text-ink-gray-6'
		"
	/>
</template>
