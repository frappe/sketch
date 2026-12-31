<script setup lang="ts">
// What a tweak changes, in a row of the list: a swatch or an icon, and the words.
import type { TweakItem } from '../shared/tweak'

defineProps<{ changes: TweakItem['changes'] }>()
</script>

<template>
	<span v-if="changes.length" class="mt-0.5 flex flex-wrap items-center gap-2 text-p-xs text-ink-gray-6">
		<span v-for="(c, ci) in changes" :key="ci" class="inline-flex items-center gap-1">
			<span v-if="c.icon" class="size-3.5 shrink-0 text-ink-gray-5" :class="c.icon" aria-hidden="true" />
			<span v-else-if="c.swatch?.kind === 'ink'" class="size-2.5 shrink-0 rounded-full bg-current" :class="c.swatch.cls" aria-hidden="true" />
			<span v-else-if="c.swatch?.kind === 'bg'" class="size-2.5 shrink-0 rounded-full border border-outline-gray-2" :class="c.swatch.cls" aria-hidden="true" />
			<span v-else-if="c.swatch" class="size-2.5 shrink-0 rounded-full border-2 border-solid" :class="c.swatch.cls" aria-hidden="true" />
			{{ c.text }}
		</span>
	</span>
</template>
