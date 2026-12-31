<script setup lang="ts">
// What the canvas says when it has nothing to draw: a title, a line under it, and what to do about it. Every word is text.
import { Button } from 'frappe-ui'
import { centred } from './store'

defineProps<{ title: string; text: string; action?: string; busy?: boolean }>()
defineEmits<{ act: [] }>()
</script>

<template>
	<div class="pointer-events-none absolute inset-y-0 z-10 flex w-80 max-w-[calc(100%-82px)] flex-col items-center justify-center py-4 text-center" :style="centred" role="status">
		<slot />
		<h1 class="text-lg-semibold text-ink-gray-8">{{ title }}</h1>
		<p v-if="text" class="pointer-events-auto mt-1.5 max-h-[50vh] overflow-y-auto whitespace-pre-line text-p-sm text-ink-gray-6 [overflow-wrap:anywhere]">{{ text }}</p>
		<Button v-if="action" class="pointer-events-auto mt-4" variant="subtle" :label="action" :loading="busy" @click="$emit('act')" />
	</div>
</template>
