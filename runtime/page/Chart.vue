<script setup lang="ts">
import { useElementSize } from '@vueuse/core'
import { computed, onMounted, shallowRef, useTemplateRef } from 'vue'

// Numbers over days, weeks or months, drawn by frappe-ui's own charts. `mark` turns a point red and `marked` says what
// the red ones are. A point with no value is a day with no number.
type Point = { label: string; value?: number | null; mark?: boolean }
const props = defineProps<{ points: Point[]; kind?: 'bar' | 'line'; marked?: string; unit?: string }>()

// The charts are 1 MB, so only a page with a chart on it asks for them. The box has its height from the start.
const charts = shallowRef<typeof import('frappe-ui/charts')>()
const box = useTemplateRef<HTMLElement>('box')
const { width } = useElementSize(box)

const kind = computed(() => props.kind ?? (props.points.length > 14 ? 'line' : 'bar'))
const marks = computed(() => props.points.some((p) => p.mark))
const print = (value: number) => value.toLocaleString('en')

// A place in the row and not the label, because two weeks have two Mondays. On a line the red points lie over the blue
// line. A bar is one or the other.
const rows = computed(() =>
  props.points.map((p, at) => ({ at, blue: p.mark && kind.value === 'bar' ? null : p.value, red: p.mark ? p.value : null })),
)
const keys = computed(() => (marks.value ? ['blue', 'red'] : ['blue']))

// Inside the bars, as frappe-ui prints a stack. Where one number has no room, all of them go above, so they read as one row.
const inside = computed(() => {
  const most = Math.max(...props.points.map((p) => Math.abs(p.value ?? 0)))
  const bar = Math.min(32, ((width.value - 40) / props.points.length) * 0.62)
  return props.points.every(({ value }) => value == null || (Math.abs(value) >= most / 10 && print(value).length * 7 <= bar))
})
const above = { label: { position: 'top', color: 'var(--ink-gray-6)' } }
// On a line only the red points carry a number, over a peak and under a dip. ECharts drops points on a narrow line, and
// a red one has to stay.
const dips = computed(() => {
  const at = (i: number) => props.points[i]?.value ?? -Infinity
  return props.points.every((p, i) => !p.mark || (p.value != null && p.value < Math.max(at(i - 1), at(i + 1))))
})
const point = computed(() => ({ showAllSymbol: true, label: { position: dips.value ? 'bottom' : 'top' } }))
const series = computed(() => {
  const line = kind.value === 'line'
  const both = { type: kind.value, format: print, echartOptions: line ? point.value : inside.value ? undefined : above }
  return {
    blue: { ...both, label: props.marked ? 'Other' : props.unit || 'Value', color: 'var(--chart-categorical-1)', showDataLabels: !line },
    red: { ...both, label: props.marked ?? 'Marked', color: 'var(--chart-categorical-9)', showDataLabels: true, showDataPoints: true },
  }
})

const options = {
  animation: false,
  // ECharts takes the height of a line of text from the width of a Chinese character. On a machine without a Chinese
  // font that is the narrow "missing" box, and the names under the chart lose their lower half.
  xAxis: { axisLabel: { lineHeight: 14 } },
}

const text = (p: Point) =>
  `${p.label}: ${p.value == null ? 'no number' : [print(p.value), props.unit].filter(Boolean).join(' ')}${p.mark && props.marked ? ` (${props.marked})` : ''}`

// A check takes its picture once the bars or the line are there.
async function drawn() {
  for (let i = 0; i < 300 && !box.value?.querySelector('[data-slot=chart-plot] svg path'); i++) await new Promise(requestAnimationFrame)
}
onMounted(() => {
  const ready = import('frappe-ui/charts').then((module) => {
    charts.value = module
    return drawn()
  })
  ;(window as any).__sketchLater?.(ready)
})
</script>

<template>
  <!-- The height is a class, so the chart is measured and drawn once the page's own styles are in. -->
  <div ref="box" class="relative h-80" :class="!marked && '[&_[data-slot=chart-legend]]:hidden'">
    <ul class="sr-only">
      <li v-for="(p, i) in points" :key="i">{{ text(p) }}</li>
    </ul>
    <component
      :is="kind === 'line' ? charts.LineChart : charts.BarChart"
      v-if="charts"
      :data="rows"
      x="at"
      :y="keys"
      :series-config="series"
      :x-axis="{ type: 'category', format: (at: number) => points[at]?.label ?? '' }"
      :y-axis="{ title: unit }"
      :echart-options="options"
      stacked
    >
      <template #tooltip="{ rows: [row] }">
        <p class="text-p-sm text-ink-gray-7">{{ text(points[row.at]) }}</p>
      </template>
    </component>
  </div>
</template>
