<script setup lang="ts">
// The theme and the zoom, in the bottom right corner.
import { computed } from 'vue'
import { Button, Divider, KeyboardShortcut, Tooltip } from 'frappe-ui'
import { pickTheme } from '../shell/theme'
import { fitAll, layout, view, zoomStep } from './camera'
import { bar, dark } from './look'

const empty = computed(() => !layout.value?.tiles.size)
// The button shows what it switches to.
const other = computed(() => (dark.value ? { theme: 'light' as const, icon: 'lucide-sun' } : { theme: 'dark' as const, icon: 'lucide-moon' }))
</script>

<template>
	<div class="absolute bottom-4 right-4 z-20 flex items-center gap-1 p-1" :class="bar" role="toolbar" aria-label="View">
		<Tooltip :text="`Switch to ${other.theme}`">
			<Button variant="ghost" :icon="other.icon" :aria-label="`Switch to ${other.theme}`" @click="pickTheme(other.theme)" />
		</Tooltip>
		<Divider orientation="vertical" flex-item class="mx-1" />
		<Tooltip>
			<Button variant="ghost" icon="lucide-minus" aria-label="Zoom out" :disabled="empty" @click="zoomStep(1 / 1.3)" />
			<template #content><span class="flex items-center gap-2">Zoom out <KeyboardShortcut combo="-" /></span></template>
		</Tooltip>
		<Tooltip>
			<Button variant="ghost" class="min-w-[58px] tabular-nums" aria-label="Fit all" :disabled="empty" @click="fitAll">{{ view.zoom }}%</Button>
			<template #content><span class="flex items-center gap-2">Fit all <KeyboardShortcut combo="0" /></span></template>
		</Tooltip>
		<Tooltip>
			<Button variant="ghost" icon="lucide-plus" aria-label="Zoom in" :disabled="empty" @click="zoomStep(1.3)" />
			<template #content><span class="flex items-center gap-2">Zoom in <KeyboardShortcut combo="+" /></span></template>
		</Tooltip>
	</div>
</template>
