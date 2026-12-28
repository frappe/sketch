<script setup lang="ts">
// The heading of a section in an overview: an area of States, a set of Variants. A hairline as wide as the section, and its
// name, 14px on screen from the scale the view opens at. It shrinks with the canvas below that and holds 11px, so it is still
// there when everything else is too small to read. It stands on the tiles, not on the hairline: at any zoom a name is nearest
// to what it names.
import { vSized } from './camera'
import type { Head } from './layout'

// `foot`: from the tiles up to the name, on screen at `openK`. `least`: never less than this, where something else stands
// between the two. `of`: the first tile under it.
const props = defineProps<{ at: Head; openK: number; foot: number; least?: number; of?: string }>()
const clamp = (lo: number, n: number, hi: number) => Math.min(hi, Math.max(lo, n))
const sized = (k: number) => {
	const zoom = k / props.openK
	const size = clamp(11 / 14, zoom, 1) / k
	const up = Math.max(Math.min(props.foot / props.openK, props.foot / k), (props.least ?? 0) / k)
	return { width: `${props.at.w / size}px`, paddingTop: `${12 * clamp(0.2, zoom, 1)}px`, transform: `translateY(calc(-100% - ${up}px)) scale(${size})` }
}
</script>

<template>
	<div v-sized="sized" :data-head-of="of" class="absolute flex origin-bottom-left items-baseline gap-1.5 border-t border-outline-gray-2" :style="{ left: `${at.x}px`, top: `${at.y}px` }"><slot /></div>
</template>
