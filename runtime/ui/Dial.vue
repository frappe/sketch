<script setup lang="ts">
// A ring that fills: a timer, a day's goal, a score. frappe-ui's DonutChart with one part drawn and the rest its track.
import { computed, defineAsyncComponent } from 'vue'
const props = withDefaults(defineProps<{ value: number; max?: number; title: string; sub?: string; size?: 'sm' | 'md' | 'lg' }>(), { max: 100, size: 'lg' })
const Donut = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.DonutChart))
const part = computed(() => Math.min(1, Math.max(0, props.value / (props.max || 1))))
const data = computed(() => [{ name: 'Done', n: part.value }, { name: 'Left', n: 1 - part.value }])
const SIZE = { sm: 'size-24', md: 'size-40', lg: 'size-64' }
const RING = { sm: ['80%', '100%'], md: ['84%', '100%'], lg: ['89%', '100%'] }
const TITLE = { sm: 'text-lg-semibold', md: 'text-2xl-semibold', lg: 'text-9xl-semibold' }
// The time in a large ring is what people read from across the room: the one text over 18px.
// The track is a whole ring, and the part done lies on it with round ends.
const ring = (z: number, slices: { value: number; itemStyle: object }[]) => ({ type: 'pie', z, silent: true, radius: RING[props.size], itemStyle: { borderRadius: 99, borderWidth: 0 }, label: { show: false }, emphasis: { disabled: true }, data: slices })
const options = computed(() => ({ series: [
  ring(1, [{ value: 1, itemStyle: { color: 'var(--surface-gray-3)' } }]),
  ring(2, [{ value: part.value, itemStyle: { color: 'var(--chart-sequential-1)' } }, { value: 1 - part.value, itemStyle: { color: 'transparent' } }]),
] }))
</script>

<template>
  <div data-dial class="relative shrink-0 [&_[data-slot=chart-legend]]:hidden" :class="SIZE[size]" role="img" :aria-label="[title, sub].filter(Boolean).join(', ')">
    <Donut :data="data" category="name" value="n" :echart-options="options" class="pointer-events-none h-full"><template #center><span /></template></Donut>
    <div class="absolute inset-0 grid place-content-center px-4 text-center">
      <div class="tabular-nums text-ink-gray-9" :class="TITLE[size]">{{ title }}</div>
      <div v-if="sub" class="text-ink-gray-6" :class="size === 'sm' ? 'mt-0.5 text-xs' : 'mt-2 text-base'">{{ sub }}</div>
    </div>
  </div>
</template>
