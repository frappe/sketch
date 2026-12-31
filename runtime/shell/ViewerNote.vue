<script setup lang="ts">
// "Better on a laptop" over a page on a phone: for a design drawn for a bigger screen (the frame says so, `page.wide`),
// and for Tweak, whose panel and page share one small screen. Over the pill and the annotate bar, never over their
// boxes and sheets, and closed for good once closed (LaptopNote.vue).
import { computed } from 'vue'
import { useWindowSize } from '@vueuse/core'
import LaptopNote from '../../frontend/src/components/LaptopNote.vue'
import { active, enabled, mode } from './annotate'
import { canvas } from './canvas'
import { INSET } from './corner'
import { page } from './frame'
import { isGuest } from './host'
import { chrome, narrow, stepAside } from './view'

const note = computed(() => {
	if (!narrow.value || canvas.open || page.dialogOpen || stepAside.value || chrome.card) return null
	if (enabled.value && !isGuest()) return active.value && mode.value === 'tweak' ? ({ place: 'tweak', text: 'Tweaking is easier on a laptop.' } as const) : null
	return page.wide ? ({ place: 'design', text: 'Made for a bigger screen. Best on a laptop.' } as const) : null
})

const { height: vh } = useWindowSize()
const bottom = computed(() => {
	const tops = [chrome.pill, chrome.bar].filter((b) => !!b && b.top > vh.value / 2).map((b) => b!.top)
	return vh.value - Math.min(vh.value, ...tops) + INSET
})
</script>

<template>
	<div v-if="note" class="pointer-events-auto fixed inset-x-3 z-50" :style="{ bottom: `${bottom}px` }">
		<LaptopNote :key="note.place" floating :place="note.place" :text="note.text" />
	</div>
</template>
