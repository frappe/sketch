<script setup lang="ts">
// Every chart, framed: a frappe-ui chart in a Panel, with the figure it explains above it. One prop, `kind`, picks
// the chart, in frappe-ui's own colours; `x` is always the column that names things and `y` the one that counts them. Data given as
// { '3M': rows, '1Y': rows } draws the period tabs too.
import { computed, defineAsyncComponent, ref, useTemplateRef } from 'vue'
import { useElementSize } from '@vueuse/core'
import dayjs from 'dayjs'
import { TabButtons } from 'frappe-ui'
import Panel from './Panel.vue'
import Delta from './Delta.vue'
import { printer, type Format } from './formats'
// The chart library is large, so only a page that draws a chart downloads it.
const load = (name: string) => defineAsyncComponent(() => import('frappe-ui/charts').then((m: any) => m[name]))
const AXIS: Record<string, any> = { area: load('AreaChart'), line: load('LineChart'), bar: load('BarChart') }
const Donut = load('DonutChart'), Funnel = load('FunnelChart'), Share = load('PercentageBarChart'), Heat = load('HeatmapChart'), Year = load('CalendarHeatmapChart')
type Rows = Record<string, any>[]
const props = withDefaults(defineProps<{
  title: string; sub?: string; to?: string
  kind?: 'area' | 'line' | 'bar' | 'donut' | 'funnel' | 'share' | 'heat' | 'year'
  data: Rows | Record<string, Rows>; x: string; y: string | string[]
  /** The second name column of a heat grid: hours by `row` weekday. */
  row?: string
  value?: string | number | ((rows: Rows) => string | number); delta?: number; caption?: string; upIsGood?: boolean
  format?: Format; currency?: string; stacked?: boolean; across?: boolean
  /** A line to beat, drawn across the plot. */
  target?: number
  height?: string
}>(), { kind: 'area', upIsGood: true })

const periods = computed(() => (Array.isArray(props.data) ? [] : Object.keys(props.data)))
const picked = ref<string>()
const period = computed(() => periods.value.find((p) => p === picked.value) ?? periods.value[Math.floor(periods.value.length / 2)])
const rows = computed<Rows>(() => (Array.isArray(props.data) ? props.data : (props.data[period.value] ?? [])))
const figure = computed(() => (typeof props.value === 'function' ? props.value(rows.value) : props.value))
const ys = computed(() => [props.y].flat())
const y = computed(() => ys.value[0])
const long = computed(() => printer(props.format, false, props.currency))
const short = computed(() => printer(props.format, true, props.currency))

// Past seven slices nobody can tell them apart: the smallest join up as Other. Shares are added up, so "12" counts as 12.
const parts = computed<Rows>(() => {
  const all = rows.value.map((r) => ({ ...r, [y.value]: Number(r[y.value] ?? 0) }) as Rows[number])
  if (all.length <= 7) return all
  const big = new Set([...all].sort((a, b) => b[y.value] - a[y.value]).slice(0, 6))
  const rest = all.filter((r) => !big.has(r))
  return [...all.filter((r) => big.has(r)), { [props.x]: `Other (${rest.length})`, [y.value]: rest.reduce((n, r) => n + r[y.value], 0) }]
})

// A dot marks where a line stands now.
const last = computed(() => rows.value.length - 1)
const series = computed(() => Object.fromEntries(ys.value.map((k) => [k, {
  format: long.value,
  ...(props.kind === 'bar'
    ? { echartOptions: { barMaxWidth: props.across ? 18 : 28 } }
    : { smooth: true, echartOptions: { smoothMonotone: 'x', symbol: 'circle', showSymbol: true, symbolSize: (_: unknown, p: any) => (p.dataIndex === last.value ? 7 : 0) } }),
}])))
const goal = computed(() => (props.target === undefined ? undefined : [{ value: props.target, label: `Goal ${long.value(props.target)}`, axis: 'y' }]))
const tall = computed(() => (props.kind === 'share' ? 'h-3' : props.height) ?? { donut: 'h-40', funnel: 'h-60', year: 'h-40' }[props.kind as string] ?? 'h-56')
// A year of days needs a wide card. In a narrow one the latest weeks are drawn, at a size that can be read.
const { width } = useElementSize(useTemplateRef<HTMLElement>('plot'))
const days = computed<Rows>(() => {
  if (props.kind !== 'year' || !width.value || width.value > 560) return rows.value
  const end = rows.value.reduce((m, r) => (r[props.x] > m ? r[props.x] : m), '')
  const from = dayjs(end).subtract(Math.floor((width.value - 36) / 16) * 7, 'day').format('YYYY-MM-DD')
  return rows.value.filter((r) => r[props.x] >= from)
})
// Weekdays stay level: seven short names fit in any card.
const level = computed(() => (rows.value.length <= 7 && rows.value.every((r) => String(r[props.x]).length < 6) ? { axisLabel: { rotate: 0, interval: 0 } } : {}))
const total = computed(() => parts.value.reduce((n, r) => n + r[y.value], 0))
</script>

<template>
  <Panel framed :title="title" :sub="sub" :to="to" data-chart :data-short="kind === 'share' || undefined" :class="kind === 'funnel' && 'overflow-hidden'">
    <template v-if="$slots.actions || periods.length" #actions>
      <slot name="actions" /><TabButtons v-if="periods.length" :model-value="period" :options="periods.map((p) => ({ label: p, value: p }))" @update:model-value="(v: any) => (picked = v)" />
    </template>
    <div v-if="figure !== undefined" class="mb-4 flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
      <span class="text-2xl-semibold tabular-nums text-ink-gray-9">{{ figure }}</span>
      <Delta v-if="delta" :value="delta" :up-is-good="upIsGood" />
      <span v-if="caption" class="text-base text-ink-gray-5">{{ caption }}</span>
    </div>
    <div ref="plot" class="min-h-0 shrink-0 grow" :class="[tall, kind === 'funnel' && '-mx-4 -mb-4 ps-4', kind === 'share' && '!grow-0', kind === 'donut' && 'my-auto max-h-48']">
      <component
        :is="AXIS[kind]" v-if="AXIS[kind]" :data="rows" :x="x" :y="y === undefined ? [] : ys" :series-config="series" :stacked="stacked" :reference-lines="goal"
        v-bind="kind === 'bar' ? { horizontal: across, ...(!across && { xAxis: { echartOptions: level } }) } : { xAxis: { echartOptions: { boundaryGap: false, ...level } } }" :y-axis="{ format: short }" class="h-full"
      />
      <Donut v-else-if="kind === 'donut'" :data="parts" :category="x" :value="y" :center-label="caption && figure === undefined ? caption : 'Total'" :format="long" order="rows" class="h-full [&_[data-slot=chart-legend]]:hidden" />
      <Funnel v-else-if="kind === 'funnel'" :data="rows" :category="x" :value="y" :format="long" class="h-full" />
      <Heat v-else-if="kind === 'heat'" :data="rows" :x="x" :y="row" :value="y" :format="short" class="h-full" />
      <Year v-else-if="kind === 'year'" :data="days" :date="x" :value="y" :format="long" class="h-full" />
      <Share v-else :data="parts" :category="x" :value="y" :format="long" order="rows" class="h-full [&_[data-slot=chart-legend]]:hidden" />
    </div>
    <!-- Shares are read by their list: name, value and share, one line each. -->
    <ul v-if="kind === 'share' || kind === 'donut'" class="mt-4 space-y-3">
      <li v-for="(r, i) in parts" :key="r[x]" class="flex items-center gap-2.5 text-base">
        <span class="size-2 shrink-0 rounded-full" :style="{ background: `var(--chart-categorical-${i + 1})` }" aria-hidden="true" />
        <span class="truncate text-ink-gray-8">{{ r[x] }}</span>
        <span class="ms-auto tabular-nums text-ink-gray-8">{{ long(r[y]) }}</span>
        <span class="w-9 text-end tabular-nums text-ink-gray-5">{{ Math.round((r[y] / (total || 1)) * 100) }}%</span>
      </li>
    </ul>
  </Panel>
</template>
