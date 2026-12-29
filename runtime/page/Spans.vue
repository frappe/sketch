<script setup lang="ts">
import { computed } from 'vue'
import { BLUE, RED } from './colours'
import HandNote from './HandNote.vue'
import Rich from './Rich.vue'

// What was going on when. Times are "09:12". A `red` span is the one the page is about, `gap` is time when nothing
// happened that should have. `pen` points at the first red one.
type Span = { from: string; to: string; tone?: 'blue' | 'red' | 'gap' }
const props = defineProps<{ from: string; to: string; ticks?: string[]; rows: { label: string; text?: string; spans: Span[] }[]; pen?: string }>()

const TIME = /^\d{1,2}:\d{2}$/
const minutes = (t: string) => Number(t.split(':')[0]) * 60 + Number(t.split(':')[1])
const start = computed(() => minutes(props.from))
const overnight = computed(() => minutes(props.to) <= start.value)
const end = computed(() => minutes(props.to) + (overnight.value ? 1440 : 0))
// Past midnight counts on from the evening, unless the time is nearer to the start than to the end.
function onAxis(t: string): number {
  const time = minutes(t)
  const next = time + 1440
  return overnight.value && time < start.value && (next <= end.value || start.value - time > next - end.value) ? next : time
}
// How far along `from` to `to` that is. One before the start or after the end stops at the edge.
const along = (time: number) => Math.min(100, Math.max(0, ((time - start.value) / (end.value - start.value)) * 100))
const at = (t: string) => along(onAxis(t))
// A span ends after it starts, on the next day if it must. One that began the evening before and reaches into the
// axis is that evening's, not tonight's.
function ends(s: Span) {
  const from = onAxis(s.from)
  const to = onAxis(s.to) + (onAxis(s.to) < from ? 1440 : 0)
  const day = from >= end.value && to - 1440 > start.value ? 1440 : 0
  return [along(from - day), along(to - day)]
}
function place(s: Span) {
  const [from, to] = ends(s)
  return { left: `min(${from}%, calc(100% - 3px))`, width: `max(3px, calc(${to - from}% - 2px))` }
}
const tone = { blue: BLUE, red: RED, gap: 'border border-dashed border-outline-gray-4' }

const penned = computed(() => props.rows.findIndex((row) => row.spans.some((s) => s.tone === 'red')))
const middle = computed(() => {
  const [from, to] = ends(props.rows[penned.value].spans.find((s) => s.tone === 'red')!)
  return (from + to) / 2
})
// The words go on the side with more room. The tip of the arrow is 11px in from its end.
const beside = computed(() =>
  middle.value < 50 ? { paddingLeft: `max(0px, calc(${middle.value}% - 11px))` } : { paddingRight: `max(0px, calc(${100 - middle.value}% - 11px))` },
)
// Every tick has a line of its own to read: about 7 fit on a phone, 14 on the page.
const every = (fit: number) => Math.ceil((props.ticks?.length ?? 0) / fit)
// The last one ends where the page does.
const side = (t: string) => (at(t) > 97 ? '-translate-x-full' : '-translate-x-1/2 first:translate-x-0')
const hidden = (i: number) => (i % every(14) ? 'hidden' : i % (every(14) * Math.ceil(every(7) / every(14))) ? 'max-sm:hidden' : '')

// `check` reports these lines, so the agent learns why the picture is not what it asked for.
const wrong = [props.from, props.to, ...(props.ticks ?? []), ...props.rows.flatMap((r) => r.spans.flatMap((s) => [s.from, s.to]))].filter((t) => !TIME.test(t))
if (wrong.length) console.error(`<Spans> reads times of day such as "09:00", not: ${wrong.join(', ')}`)
if (props.pen && penned.value < 0) console.error('<Spans> has `pen` and no span with `tone: \'red\'` to point it at')
</script>

<template>
  <div>
    <div v-for="(row, i) in rows" :key="i" class="mb-4">
      <div class="flex items-baseline justify-between gap-4">
        <p class="min-w-0 text-p-base-medium text-ink-gray-9"><Rich :text="row.label" /></p>
        <p v-if="row.text" class="min-w-0 text-right text-p-base tabular-nums text-ink-gray-6"><Rich :text="row.text" /></p>
      </div>
      <div class="relative mt-1.5 h-6" role="img" :aria-label="row.spans.map((s) => `${s.from} to ${s.to}`).join(', ')">
        <span v-for="(s, n) in row.spans" :key="n" class="absolute inset-y-0 rounded-[4px]" :class="tone[s.tone ?? 'blue']" :style="place(s)" />
      </div>
      <div v-if="pen && i === penned" class="mt-1 flex" :class="middle >= 50 && 'justify-end'" :style="beside">
        <HandNote points="up" :flip="middle < 50">{{ pen }}</HandNote>
      </div>
    </div>
    <div v-if="ticks?.length" class="relative h-6 border-t border-outline-gray-2" aria-hidden="true">
      <span v-for="(t, i) in ticks" :key="i" class="absolute top-2 text-xs tabular-nums text-ink-gray-5" :class="[side(t), hidden(i)]" :style="{ left: `${at(t)}%` }">{{ t }}</span>
    </div>
  </div>
</template>
