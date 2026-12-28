<script setup lang="ts">
// A tile of Variants or States: its page or the part of it, the ring when it is picked, and its words under it, or over it
// when it is one of a few that are open on their own. The keys on a tile (Enter, Space, the arrows) are in keys.ts.
import { computed, ref } from 'vue'
import { near, tabStop, vSized, view } from './camera'
import { tileRadius, type Placed } from './layout'
import { state } from './store'
import DashedEdge from './DashedEdge.vue'
import TileEdge from './TileEdge.vue'

// `above`: its words stand over it, and keep clear of the three dots (TileDots.vue). `dashed`: it is a place, not a page.
const props = defineProps<{ id: string; at: Placed; label: string; above?: boolean; dashed?: boolean; fade?: number }>()

const focused = ref(false)
const drawn = computed(() => near.has(props.id))
const on = computed(() => state.selected === props.id || state.second === props.id || focused.value)
const radius = computed(() => tileRadius(props.at.body.w))
const DOTS = 28
const words = (k: number) => {
	const { w, h } = props.at.body
	return { width: `${w * k - (props.above ? DOTS : 0)}px`, transform: `scale(${1 / k})`, top: props.above ? 'auto' : `${h + 6 / k}px`, bottom: props.above ? `${h + 8 / k}px` : 'auto' }
}
</script>

<template>
	<div
		:data-tile-id="id"
		role="button"
		:tabindex="tabStop === id ? 0 : -1"
		:aria-label="label"
		:aria-pressed="on && !focused"
		class="group absolute cursor-pointer outline-none transition-opacity duration-150"
		:style="{ left: `${at.body.x}px`, top: `${at.body.y}px`, width: `${at.body.w}px`, height: `${at.body.h}px`, opacity: fade }"
		@focus="focused = ($event.target as HTMLElement).matches(':focus-visible')"
		@blur="focused = false"
	>
		<div data-page class="absolute inset-0 overflow-hidden" :style="{ borderRadius: `${radius}px` }"><slot v-if="drawn" /></div>
		<DashedEdge v-if="dashed && drawn" :w="at.body.w" :h="at.body.h" :r="radius" :tone="on ? 'border-outline-gray-5' : 'border-outline-gray-4 group-hover:border-outline-gray-5'" />
		<TileEdge v-if="drawn" :on="on" :r="radius" :bare="dashed" />
		<div v-if="view.words && drawn" v-sized="words" class="absolute left-0 flex min-h-[18px] items-center gap-1.5" :class="above ? 'origin-bottom-left text-sm font-medium' : 'origin-top-left text-xs'"><slot name="words" :on="on" /></div>
	</div>
</template>
