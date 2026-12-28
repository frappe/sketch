<script setup lang="ts">
// The name of what is open (a screen's states, a set of variants) over its tiles, at one size on screen whatever the zoom.
import { vSized } from './camera'
import TruncText from './TruncText.vue'

const props = defineProps<{ at: { x: number; y: number; w: number }; title: string; sub: string; more?: string }>()
const sized = (k: number) => ({ width: `${props.at.w * k}px`, transform: `translateY(-100%) scale(${1 / k})` })
</script>

<template>
	<div v-sized="sized" class="absolute origin-bottom-left" :style="{ left: `${at.x}px`, top: `${at.y}px` }">
		<h2><TruncText :text="title" class="text-lg-semibold leading-[1.35] text-ink-gray-9" /></h2>
		<TruncText :text="sub" :more="more" class="mt-0.5 text-sm leading-[1.35] text-ink-gray-5" />
	</div>
</template>
