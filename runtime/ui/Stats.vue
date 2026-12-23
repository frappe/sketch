<script setup lang="ts">
// Two to six frappe-ui NumberCards. `cards` is a row of equal cards; `strip` is one card with a column for each figure;
// `lead` gives the first figure the room and its chart, and lists the rest beside it.
import { computed, defineAsyncComponent } from 'vue'
import Delta from './Delta.vue'
import Panel from './Panel.vue'
export type Stat = {
  label: string; value: number | string; icon?: string; delta?: number; caption?: string; upIsGood?: boolean
  target?: number | string; spark?: number[]; sparkAs?: 'area' | 'line' | 'bar'; progress?: number
}
const props = withDefaults(defineProps<{ items: Stat[]; look?: 'cards' | 'strip' | 'lead' }>(), { look: 'cards' })
// The chart library is large, so only a page that draws figures downloads it.
const NumberCard = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.NumberCard))
const COLS: Record<number, string> = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 5: 'lg:grid-cols-5', 6: 'lg:grid-cols-6' }
// One card without a spark in a row that has them leaves a hole, so a row draws them all or none.
const sparks = computed(() => props.look === 'lead' || props.items.every((s) => s.spark || s.progress !== undefined))
const card = (s: Stat) => ({
  title: s.label, value: s.value, target: s.target, delta: s.delta, deltaSuffix: '%', deltaCaption: s.caption, negativeIsBetter: s.upIsGood === false,
  sparkline: sparks.value && s.spark ? { data: s.spark, type: s.sparkAs ?? 'area', color: 'var(--chart-sequential-3)' } : undefined,
  progress: sparks.value && s.progress !== undefined ? { value: s.progress } : undefined,
})
</script>

<template>
  <div v-if="look === 'lead'" class="grid gap-3 sm:gap-4 lg:grid-cols-[1.75fr_1fr]">
    <NumberCard v-bind="card(items[0])" class="h-full min-h-[12rem] !rounded-6 !border-outline-gray-2 !bg-surface-base !p-4 [&_.h-12]:!h-28" />
    <Panel flush class="justify-center">
      <dl class="flex flex-1 flex-col divide-y divide-outline-gray-1 px-3">
        <div v-for="s in items.slice(1)" :key="s.label" class="flex min-h-14 flex-1 items-center gap-3">
          <span v-if="s.icon" :class="s.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
          <dt class="min-w-0 flex-1 truncate text-base text-ink-gray-7">{{ s.label }}</dt>
          <Delta v-if="s.delta" :value="s.delta" :up-is-good="s.upIsGood" />
          <dd class="min-w-16 text-end text-xl-semibold tabular-nums text-ink-gray-9">{{ s.value }}</dd>
        </div>
      </dl>
    </Panel>
  </div>
  <div v-else :data-stats="items.length" class="w-full min-w-0">
    <div class="grid grid-cols-2 max-sm:[&>*:last-child:nth-child(odd)]:col-span-2" :class="[COLS[items.length] ?? 'lg:grid-cols-4', look === 'strip' ? 'gap-px overflow-hidden rounded-6 border border-outline-gray-2 bg-[var(--outline-gray-1)]' : 'gap-3 sm:gap-4']">
      <NumberCard
        v-for="s in items" :key="s.label" v-bind="card(s)" class="h-full min-h-[6.25rem] !bg-surface-base !px-4 !py-3.5"
        :class="look === 'strip' ? '!rounded-none !border-0' : '!rounded-6 !border-outline-gray-2'"
      >
        <template v-if="s.icon" #actions><span :class="s.icon" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </NumberCard>
    </div>
  </div>
</template>
