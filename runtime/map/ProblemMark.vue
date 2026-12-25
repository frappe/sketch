<script setup lang="ts">
// A small mark beside a name: the page has a picture, and something was wrong with it.
import { Tooltip } from 'frappe-ui'

// Tooltip draws no element of its own to take a class.
defineOptions({ inheritAttrs: false })
defineProps<{ problem: string }>()
</script>

<template>
	<Tooltip>
		<span v-bind="$attrs" class="lucide-triangle-alert size-[1em] shrink-0 text-ink-amber-6" role="img" :aria-label="problem" />
		<template #content><span class="block max-w-xs [overflow-wrap:anywhere]">{{ problem }}</span></template>
	</Tooltip>
</template>
