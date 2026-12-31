<script setup lang="ts">
// The edge of a tile: a 1px line just outside the page, and a 1.5px ring 2px further out when it is selected or has the
// keyboard. Both are shadows, so they keep their size on screen at any zoom and follow the corners.
// `corners`: from the top left one round, or one for all. `bare`: the ring alone, for a tile whose edge is dashed. `card`: the
// line is there only while it is pointed at, for what it shows has an edge of its own.
import { vSized } from './camera'

const props = defineProps<{ on: boolean; corners: number[]; bare?: boolean; card?: boolean }>()
const round = (by: number) => props.corners.map((r) => `${r + by}px`).join(' ')
const edge = (k: number) => ({ boxShadow: `0 0 0 ${1 / k}px currentColor` })
const ring = (k: number) => ({ inset: `${-2 / k}px`, borderRadius: round(2 / k), boxShadow: `0 0 0 ${1.5 / k}px currentColor` })
</script>

<template>
	<div class="pointer-events-none absolute inset-0" aria-hidden="true">
		<div
			v-if="!bare"
			v-sized="edge"
			class="absolute inset-0 transition-colors duration-150 group-hover:text-[var(--outline-gray-5)]"
			:class="card ? 'text-transparent' : 'text-[var(--outline-gray-2)]'"
			:style="{ borderRadius: round(0) }"
		/>
		<div v-if="on" v-sized="ring" class="absolute text-ink-gray-8" />
	</div>
</template>
