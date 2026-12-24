<script setup lang="ts">
// Two to six frappe-ui NumberCards. `cards` is a row of equal cards; `strip` is one card with a column for each figure;
// `lead` gives the first figure the room and its chart, and lists the rest beside it.
import { computed, defineAsyncComponent } from 'vue'
import Delta from './Delta.vue'
import Panel from './Panel.vue'
import { useSurface, type Surface } from './surfaces'
export type Stat = {
  label: string; value: number | string; icon?: string; delta?: number; caption?: string; upIsGood?: boolean
  target?: number | string; spark?: number[]; sparkAs?: 'area' | 'line' | 'bar'; progress?: number
}
const props = withDefaults(defineProps<{ items: Stat[]; look?: 'cards' | 'strip' | 'lead'; surface?: Surface }>(), { look: 'cards', surface: 'outline' })
const { drawn, card: frame } = useSurface(() => props.surface)
// The chart library is large, so only a page that draws figures downloads it.
const NumberCard = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.NumberCard))
const COLS: Record<number, string> = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 5: 'lg:grid-cols-5', 6: 'lg:grid-cols-6' }
// One card without a spark in a row that has them leaves a hole, so a row draws them all or none.
const sparks = computed(() => (props.look === 'lead' && !!props.items[0].spark) || props.items.every((s) => s.spark || s.progress !== undefined))
// The spark drawn as a curve: points added between the real ones, on a line that passes through each and never overshoots it.
function smooth(d: number[]) {
  if (d.length < 3) return d
  const step = d.slice(1).map((v, i) => v - d[i])
  const slope = d.map((_, i) => {
    const before = step[i - 1] ?? step[0], after = step[i] ?? step[step.length - 1]
    return before * after <= 0 ? 0 : (2 * before * after) / (before + after)
  })
  const between = (i: number, t: number) => d[i] + t * (slope[i] + t * (3 * step[i] - 2 * slope[i] - slope[i + 1] + t * (slope[i] + slope[i + 1] - 2 * step[i])))
  return [...step.flatMap((_, i) => Array.from({ length: 8 }, (_, n) => between(i, n / 8))), d[d.length - 1]]
}
const card = (s: Stat) => ({
  title: s.label, value: s.value, target: s.target, delta: s.delta, deltaSuffix: '%', deltaCaption: s.caption, negativeIsBetter: s.upIsGood === false,
  sparkline: sparks.value && s.spark ? { data: s.sparkAs === 'bar' ? s.spark : smooth(s.spark), type: s.sparkAs ?? 'area' } : undefined,
  progress: sparks.value && s.progress !== undefined ? { value: s.progress } : undefined,
})
</script>

<template>
  <div v-if="look === 'lead' && items[0].spark" class="grid gap-3 sm:gap-4 lg:grid-cols-[1.75fr_1fr]">
    <NumberCard v-bind="card(items[0])" :card="false" :data-ground="drawn" class="h-full min-h-[12rem] rounded-6 p-4 [&_.h-12]:!h-28" :class="frame" />
    <Panel flush surface="gray" class="justify-center">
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
  <!-- A strip is one card: hairlines between its columns are the gaps, showing what is under them. -->
  <div v-else :data-stats="items.length" :data-ground="look === 'strip' ? drawn : undefined" class="w-full min-w-0" :class="look === 'strip' && ['overflow-hidden rounded-6', frame]">
    <div class="grid grid-cols-2 max-sm:[&>*:last-child:nth-child(odd)]:col-span-2" :class="[COLS[items.length] ?? 'lg:grid-cols-4', look === 'strip' ? 'gap-px bg-[var(--outline-gray-1)]' : 'gap-3 sm:gap-4']">
      <NumberCard
        v-for="s in items" :key="s.label" v-bind="card(s)" :card="false" :data-ground="look === 'strip' ? undefined : drawn" class="h-full min-h-[6.25rem] px-4 py-3.5"
        :class="look === 'strip' ? '!bg-[var(--ground)]' : ['rounded-6', frame]"
      >
        <template v-if="s.icon" #actions><span :class="s.icon" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </NumberCard>
    </div>
  </div>
</template>
