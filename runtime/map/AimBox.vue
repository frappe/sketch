<script setup lang="ts">
// The outline of the element a comment or a note would be on, as the tools draw it on the prototype's own page
// (runtime/shell/Toolbar.vue). It stands over the canvas, so its line is as thin at any zoom.
import { computed } from 'vue'
import { pageOf } from './keys'
import { aim } from './talk'

const place = computed(() => {
	const on = aim.value
	const page = on && pageOf(on.key)?.getBoundingClientRect()
	const canvas = page && pageOf(on.key)!.closest('[data-tool]')?.getBoundingClientRect()
	if (!canvas) return null
	const { left, top, width, height } = on.box
	return { transform: `translate(${page.left - canvas.left + left * page.width}px, ${page.top - canvas.top + top * page.height}px)`, width: `${width * page.width}px`, height: `${height * page.height}px` }
})
</script>

<template>
	<div v-if="place" data-aim class="pointer-events-none absolute left-0 top-0 rounded-[4px] border-[1.5px] border-outline-blue-6" :style="place" />
</template>
