<script setup lang="ts">
// The dashed outline of a place with nothing in it, one pixel wide on screen at any zoom.
import { vSized } from './camera'

const props = defineProps<{ w: number; h: number; r: number; tone: string }>()
const sized = (k: number) => ({ width: `${props.w * k}px`, height: `${props.h * k}px`, borderRadius: `${props.r * k}px`, transform: `scale(${1 / k})` })
</script>

<template>
	<div v-sized="sized" class="pointer-events-none absolute left-0 top-0 origin-top-left border border-dashed transition-colors duration-150" :class="tone" aria-hidden="true" />
</template>
