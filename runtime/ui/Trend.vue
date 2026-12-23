<script setup lang="ts">
// The one figure a page is about, over its chart: a big number, its change, and a calm single-colour plot.
import { defineAsyncComponent } from 'vue'
import Panel from './Panel.vue'
// The chart library is large, so only a page that draws a Trend downloads it.
const AreaChart = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.AreaChart))
const BarChart = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.BarChart))
withDefaults(defineProps<{
  title: string; value: string | number; delta?: number; caption?: string; upIsGood?: boolean
  data: Record<string, any>[]; x: string; y: string; kind?: 'area' | 'bar'; format?: any; height?: string
}>(), { kind: 'area', upIsGood: true, height: 'h-52' })
const color = 'var(--chart-sequential-3)'
</script>

<template>
  <Panel :title="title">
    <template v-if="$slots.actions" #actions><slot name="actions" /></template>
    <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <span class="text-4xl-semibold tabular-nums text-ink-gray-9">{{ value }}</span>
      <span v-if="delta" class="text-base-medium tabular-nums" :class="(delta > 0) === upIsGood ? 'text-ink-green-6' : 'text-ink-red-6'">
        <span :class="delta > 0 ? 'lucide-arrow-up-right' : 'lucide-arrow-down-right'" class="me-0.5 inline-block size-4 align-[-3px]" aria-hidden="true" />{{ Math.abs(delta) }}%
      </span>
      <span v-if="caption" class="text-base text-ink-gray-5">{{ caption }}</span>
    </div>
    <div class="mt-4" :class="height">
      <AreaChart v-if="kind === 'area'" :data="data" :x="x" :y="y" :palette="[color]" :y-axis="{ format }" :series-config="{ [y]: { smooth: true } }" class="h-full" />
      <BarChart v-else :data="data" :x="x" :y="y" :palette="[color]" :y-axis="{ format }" :series-config="{ [y]: { echartOptions: { barMaxWidth: 28 } } }" class="h-full" />
    </div>
  </Panel>
</template>
