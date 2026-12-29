<script setup lang="ts">
// A week of timed things: classes, shifts, appointments. Overlaps sit side by side. On a phone it is a list by day.
import { computed, useTemplateRef } from 'vue'
import { useElementSize } from '@vueuse/core'
import Mark from './Mark.vue'
import { DOT, PALE, type Tone } from './tones'
export type Slot = { id: string | number; day: number; start: number; end: number; title: string; sub?: string; person?: string; tone?: Tone }
// `day` counts from 0, the first day shown. `start` and `end` are hours: 9.5 is 9:30.
const props = withDefaults(defineProps<{ days: { label: string; date?: string | number; today?: boolean }[]; items: Slot[]; from?: number; to?: number; now?: number }>(), { from: 7, to: 20 })
const emit = defineEmits<{ open: [item: Slot] }>()
// The day runs from `from` to `to`, and further when something starts before or ends after.
const first = computed(() => Math.floor(Math.min(props.from, ...props.items.map((i) => i.start))))
const last = computed(() => Math.ceil(Math.max(props.to, ...props.items.map((i) => i.end))))
const hours = computed(() => Array.from({ length: last.value - first.value }, (_, i) => first.value + i))
// An hour is 56px, or taller when the day would leave the frame part empty.
const { height } = useElementSize(useTemplateRef<HTMLElement>('frame'))
const hour = computed(() => Math.max(60, (height.value - 53) / hours.value.length))
const clock = (h: number) => `${((Math.floor(h) + 11) % 12) + 1}${h % 1 ? `:${String(Math.round((h % 1) * 60)).padStart(2, '0')}` : ''}${h >= 12 ? ' PM' : ' AM'}`
const laid = computed(() => props.days.map((_, day) => {
  const items = props.items.filter((i) => i.day === day).sort((a, b) => a.start - b.start || b.end - a.end)
  const out: (Slot & { lane: number; lanes: number })[] = []
  let group: (Slot & { lane: number; lanes: number })[] = []
  let until = -1
  const close = () => { const lanes = Math.max(1, ...group.map((g) => g.lane + 1)); group.forEach((g) => (g.lanes = lanes)); group = [] }
  for (const i of items) {
    if (i.start >= until) close()
    const busy = new Set(group.filter((g) => g.end > i.start).map((g) => g.lane))
    let lane = 0
    while (busy.has(lane)) lane++
    const placed = { ...i, lane, lanes: 1 }
    group.push(placed); out.push(placed); until = Math.max(until, i.end)
  }
  close()
  return out
}))
// A day with three or more things at once gets a wider column, so their titles still show.
const tracks = computed(() => laid.value.map((d) => { const n = Math.max(1, ...d.map((i) => i.lanes)); return `minmax(${Math.max(7, n * 5)}rem, ${Math.max(1, n / 2)}fr)` }).join(' '))
const place = (i: Slot & { lane: number; lanes: number }) => ({
  top: `${(i.start - first.value) * hour.value + 1}px`, height: `${(i.end - i.start) * hour.value - 3}px`,
  insetInlineStart: `calc(${(i.lane / i.lanes) * 100}% + 2px)`, width: `calc(${100 / i.lanes}% - 5px)`,
})
</script>

<template>
  <div ref="frame" class="-mx-3 -mt-4 min-h-0 flex-1 overflow-auto sm:-mx-5 max-md:hidden">
    <div class="sticky top-0 z-20 grid border-b border-outline-gray-1 bg-surface-base" :style="{ gridTemplateColumns: `3.75rem ${tracks}` }">
      <span />
      <div v-for="d in days" :key="d.label" class="flex h-11 items-center justify-center gap-1.5 border-s border-outline-gray-1 px-2.5 text-base">
        <span class="text-ink-gray-6">{{ d.label }}</span>
        <span class="tabular-nums" :class="d.today ? 'grid h-6 min-w-6 place-items-center rounded-2 bg-surface-red-7 px-1.5 text-sm-medium text-ink-base' : 'text-base-medium text-ink-gray-9'">{{ d.date }}</span>
      </div>
    </div>
    <div class="relative grid" :style="{ gridTemplateColumns: `3.75rem ${tracks}`, height: `${hours.length * hour + 8}px` }">
      <div class="relative"><span v-for="(h, i) in hours" v-show="i" :key="h" class="absolute end-2.5 -translate-y-1/2 text-xs tabular-nums text-ink-gray-5" :style="{ top: `${i * hour}px` }">{{ clock(h) }}</span></div>
      <div v-for="(d, day) in laid" :key="day" class="relative border-s border-outline-gray-1">
        <span v-for="(h, i) in hours" v-show="i" :key="h" class="absolute inset-x-0 border-t border-outline-gray-1" :style="{ top: `${i * hour}px` }" aria-hidden="true" />
        <span v-if="now !== undefined && now >= first && now <= last && days[day].today" class="absolute inset-x-0 z-10 border-t-2 border-outline-red-3" :style="{ top: `${(now - first) * hour}px` }" aria-hidden="true" />
        <button v-for="i in d" :key="i.id" type="button" data-dense class="absolute flex flex-col overflow-hidden rounded-4 py-1.5 ps-3.5 pe-2 text-start transition-opacity hover:opacity-80" :class="PALE[i.tone ?? 'blue']" :style="place(i)" @click="emit('open', i)">
          <span :class="DOT[i.tone ?? 'blue']" class="absolute inset-y-1.5 start-1.5 w-0.5 rounded-full" aria-hidden="true" />
          <span class="w-full shrink-0 truncate text-sm-semibold">{{ i.title }}</span>
          <span v-if="(i.end - i.start) * hour >= 44" class="mt-1 w-full shrink-0 truncate text-xs opacity-80">{{ clock(i.start) }}{{ i.sub ? ` · ${i.sub}` : '' }}</span>
          <span v-if="i.person && i.person !== i.title && (i.end - i.start) * hour >= 72" class="mt-auto flex w-full min-w-0 items-center gap-1.5 text-xs"><Mark :person="i.person" class="!size-4" /><span class="truncate">{{ i.person }}</span></span>
        </button>
      </div>
    </div>
  </div>
  <div class="space-y-5 md:hidden">
    <section v-for="(d, day) in laid" v-show="d.length" :key="day">
      <h3 class="mb-2 text-base-semibold text-ink-gray-9">{{ days[day].label }} {{ days[day].date }}</h3>
      <button v-for="i in d" :key="i.id" type="button" class="flex w-full items-center gap-3 border-b border-outline-gray-1 py-3 text-start" @click="emit('open', i)">
        <span class="w-16 shrink-0 text-sm tabular-nums text-ink-gray-6">{{ clock(i.start) }}</span><span :class="DOT[i.tone ?? 'blue']" class="h-8 w-1 shrink-0 rounded-full" />
        <span class="min-w-0 flex-1"><span class="block truncate text-base-medium text-ink-gray-9">{{ i.title }}</span><span class="mt-1 block truncate text-sm text-ink-gray-6">{{ i.sub ?? i.person }}</span></span>
        <Mark v-if="i.person" :person="i.person" />
      </button>
    </section>
  </div>
</template>
