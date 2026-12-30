<script setup lang="ts">
// Two to six frappe-ui NumberCards. `cards` is a row of equal cards; `strip` is one card with a plain column for each figure;
// `lead` gives the first figure the room and its chart, and lists the rest beside it.
import { computed, defineAsyncComponent } from 'vue'
import Delta from './Delta.vue'
import { useSurface } from './surfaces'
export type Stat = {
  label: string; value: number | string; icon?: string; delta?: number; caption?: string; upIsGood?: boolean
  target?: number | string; spark?: number[]; sparkAs?: 'area' | 'line' | 'bar'; progress?: number
}
const props = withDefaults(defineProps<{ items: Stat[]; look?: 'cards' | 'strip' | 'lead' }>(), { look: 'cards' })
const { drawn, card: frame } = useSurface()
// Figures with nothing to compare them with. `check` asks whether the page needs them (`data-plain`).
const plain = computed(() => (props.items.every((s) => !s.spark && s.delta === undefined && s.target === undefined && s.progress === undefined) ? props.items.length : undefined))
// The figures as people read them: `check` looks for them elsewhere on the page (`data-values`).
const values = computed(() => props.items.map((s) => String(s.value)).join('|'))
// The chart library is large, so only a page that draws figures downloads it.
const NumberCard = defineAsyncComponent(() => import('frappe-ui/charts').then((m) => m.NumberCard))
const COLS: Record<number, string> = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 5: 'lg:grid-cols-5', 6: 'lg:grid-cols-6' }
// One card without a spark in a row that has them leaves a hole, so a row draws them all or none. A strip is the plain look.
const sparks = computed(() => (props.look === 'lead' && !!props.items[0].spark) || (props.look === 'cards' && props.items.every((s) => s.spark || s.progress !== undefined)))
// NumberCard stretches every line to the full height, so a change of 1% draws the same mountains as one of 60%. The line
// takes the height its change has earned instead: half its size is a full swing, and a steady figure is nearly flat.
const swing = (d: number[]) => { const hi = Math.max(...d); return Math.min(1, Math.max(0.12, ((hi - Math.min(...d)) / (Math.abs(hi) || 1)) * 2)) }
const line = (s: Stat) => (s.spark && s.sparkAs !== 'bar' ? { '--swing': `${swing(s.spark) * 100}%`, '--lift': `${(1 - swing(s.spark)) * 35}%` } : undefined)
// NumberCard's figure is 20px, and 18 is the largest text on a page.
const FIGURE = '[&_.text-3xl-semibold]:!text-2xl'
const LINE = '[&_.h-12>svg]:absolute [&_.h-12>svg]:bottom-[var(--lift)] [&_.h-12>svg]:h-[var(--swing)]'
// What `check` reports about these figures (`data-off`): two lines of one shape, or a line that says the opposite of its change.
const shape = (d: number[]) => { const lo = Math.min(...d), hi = Math.max(...d); return d.map((v) => (v - lo) / (hi - lo || 1)) }
const off = computed(() => {
  if (!sparks.value) return undefined
  const drawn = props.items.filter((s) => s.spark && s.spark.length > 3)
  for (const [i, a] of drawn.entries()) {
    const twin = drawn.slice(i + 1).find((b) => b.spark!.length === a.spark!.length && shape(a.spark!).every((v, n) => Math.abs(v - shape(b.spark!)[n]) < 0.08))
    if (twin) return `the figures "${a.label}" and "${twin.label}" draw the same line: give each its own numbers`
    const first = a.spark![0], last = a.spark![a.spark!.length - 1]
    if (a.delta && Math.abs(last - first) > Math.abs(first) * 0.05 && Math.sign(last - first) !== Math.sign(a.delta)) return `the figure "${a.label}" says ${a.delta > 0 ? 'up' : 'down'} ${Math.abs(a.delta)}% over a line that goes ${a.delta > 0 ? 'down' : 'up'}: make them agree`
  }
})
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
  <div v-if="look === 'lead' && items[0].spark" :data-off="off" class="grid gap-3 sm:gap-4 lg:grid-cols-[1.75fr_1fr]">
    <NumberCard v-bind="card(items[0])" :card="false" :data-ground="drawn" class="h-full min-h-48 rounded-6 p-4 [&_.h-12]:!h-28" :class="[frame, LINE, FIGURE]" :style="line(items[0])" />
    <div :data-ground="drawn" class="flex rounded-6" :class="frame">
      <dl class="flex min-w-0 flex-1 flex-col divide-y divide-outline-gray-1 px-4 py-1">
        <div v-for="s in items.slice(1)" :key="s.label" class="flex min-h-14 flex-1 items-center gap-3">
          <span v-if="s.icon" :class="s.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
          <dt class="min-w-0 flex-1 truncate text-base text-ink-gray-7">{{ s.label }}</dt>
          <Delta v-if="s.delta" :value="s.delta" :up-is-good="s.upIsGood" />
          <dd class="min-w-16 text-end text-lg-semibold tabular-nums text-ink-gray-9">{{ s.value }}</dd>
        </div>
      </dl>
    </div>
  </div>
  <!-- A strip is one card: hairlines between its columns are the gaps, showing what is under them. -->
  <div v-else :data-stats="items.length" :data-values="values" :data-plain="plain" :data-off="off" :data-ground="look === 'strip' ? drawn : undefined" class="w-full min-w-0" :class="look === 'strip' && ['overflow-hidden rounded-6', frame]">
    <div class="grid grid-cols-2 max-sm:[&>*:last-child:nth-child(odd)]:col-span-2" :class="[COLS[items.length] ?? 'lg:grid-cols-4', look === 'strip' ? 'gap-px bg-[var(--outline-gray-1)]' : 'gap-3 sm:gap-4']">
      <NumberCard
        v-for="s in items" :key="s.label" v-bind="card(s)" :card="false" :data-ground="look === 'strip' ? undefined : drawn" class="h-full min-h-25 px-4 py-3.5"
        :class="[FIGURE, look === 'strip' ? '!bg-[var(--ground)]' : ['rounded-6', frame, LINE]]" :style="line(s)"
      >
        <template v-if="s.icon" #actions><span :class="s.icon" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </NumberCard>
    </div>
  </div>
</template>
