<script setup lang="ts">
// A row of two to four frappe-ui NumberCards, one size, on the same surface as a Panel. Give every card in the row a
// `spark`, or none, so they stay one height.
import { defineAsyncComponent } from 'vue'
export type Stat = {
  label: string; value: number | string; icon?: string; delta?: number; caption?: string; upIsGood?: boolean
  target?: number | string; spark?: number[]; sparkAs?: 'area' | 'line' | 'bar'; progress?: number
}
defineProps<{ items: Stat[] }>()
// The chart library is large, so only a page that draws figures downloads it.
const NumberCard = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.NumberCard))
const COLS: Record<number, string> = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 5: 'lg:grid-cols-5' }
</script>

<template>
  <div class="grid grid-cols-2 gap-3 sm:gap-4" :class="COLS[items.length] ?? 'lg:grid-cols-4'">
    <NumberCard
      v-for="s in items" :key="s.label" class="h-full min-h-[6.25rem] !rounded-6 !border-outline-gray-2 !bg-surface-base !px-4 !py-3.5"
      :title="s.label" :value="s.value" :target="s.target" :delta="s.delta" delta-suffix="%" :delta-caption="s.caption" :negative-is-better="s.upIsGood === false"
      :sparkline="s.spark ? { data: s.spark, type: s.sparkAs ?? 'area', color: 'var(--chart-sequential-3)' } : undefined" :progress="s.progress !== undefined ? { value: s.progress } : undefined"
    >
      <template v-if="s.icon" #actions><span :class="s.icon" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
    </NumberCard>
  </div>
</template>
