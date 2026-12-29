<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { arrange, arrow, loop, type Box, type Drawing } from './pen'
import Heading from './Heading.vue'
import Shot, { type Part } from './Shot.vue'

// A screenshot somebody went over with a pen: each note is a loop around a place, a few words in the margin nearest to it
// (left, right, above or below), and an arrow between them. Places are in percent of the whole screenshot, also when only
// the `crop` of it shows. Without room for margins the loops carry numbers, and the words go under the picture.
type Note = Part & { text: string; good?: boolean }
const props = withDefaults(defineProps<{ src: string; alt: string; label?: string; crop?: Part; notes?: Note[] }>(), { notes: () => [] })

const ROOM = 720
// What a window keeps for the label, and for a note above and below.
const AROUND = 200

const seen = computed<Part>(() => props.crop ?? { x: 0, y: 0, width: 100, height: 100 })
const places = computed(() =>
  props.notes.map((note): Box => ({
    left: (note.x - seen.value.x) / seen.value.width,
    top: (note.y - seen.value.y) / seen.value.height,
    width: note.width / seen.value.width,
    height: note.height / seen.value.height,
  })),
)

const root = ref<HTMLElement>()
const list = ref<HTMLElement>()
const words = () => [...(list.value?.children ?? [])] as HTMLElement[]
const ratio = ref(0)
const beside = ref(true)
const drawing = ref<Drawing>()
const loops = ref<{ path: string; left: string; top: string }[]>([])

function draw() {
  if (!root.value || !ratio.value) return
  const width = root.value.clientWidth
  beside.value = width >= ROOM
  if (beside.value) {
    drawing.value = arrange(words().map((e) => ({ width: e.offsetWidth, height: e.offsetHeight })), places.value, width, ratio.value, Math.max(360, window.innerHeight - AROUND))
    return
  }
  const height = width / ratio.value
  loops.value = places.value.map((place) => {
    const box = { left: place.left * width - 3, top: place.top * height - 3, width: place.width * width + 6, height: place.height * height + 6 }
    return { path: loop(box), left: `${Math.max(10, box.left)}px`, top: `${Math.max(10, box.top)}px` }
  })
}
const margins = computed(() => {
  if (!beside.value || !drawing.value) return
  const { picture, height } = drawing.value
  return { marginLeft: `${picture.left}px`, width: `${picture.width}px`, paddingTop: `${picture.top}px`, minHeight: `${height}px` }
})
// A note taken away is gone before the rest is drawn again, and its loop goes with it.
const lines = computed(() =>
  (beside.value ? (drawing.value?.notes ?? []).map((note) => ({ loop: loop(note.box), arrow: arrow(note.from, note.to) })) : loops.value.map((one) => ({ loop: one.path, arrow: '' }))).slice(0, props.notes.length),
)
const colour = (note: Note) => (note.good ? 'text-ink-green-6' : 'text-ink-red-6')

// The picture, the pen's letters and the styles all arrive after the page mounts, and each moves the words. Drawn in the
// next frame: drawing moves what is watched.
const settle = new ResizeObserver(() => requestAnimationFrame(draw))
function watchWords() {
  settle.disconnect()
  for (const one of [root.value!, ...words()]) settle.observe(one)
}
onMounted(() => {
  watchWords()
  window.addEventListener('resize', draw)
})
onBeforeUnmount(() => {
  settle.disconnect()
  window.removeEventListener('resize', draw)
})
function sized(natural: number) {
  ratio.value = natural
  draw()
}
// A page can show other notes, or another part, after a click.
watch(
  () => [props.notes, props.crop],
  () => {
    watchWords()
    draw()
  },
  { deep: true, flush: 'post' },
)

// `check` reports this line, so the agent learns why a loop is not where it meant it.
const outside = props.notes.filter((_, i) => {
  const { left, top, width, height } = places.value[i]
  return !(left >= -0.01 && top >= -0.01 && width > 0 && height > 0 && left + width <= 1.01 && top + height <= 1.01)
})
if (outside.length) {
  console.error(`<Screen> has notes outside the picture, or outside the crop of it (x, y, width and height are percent of the whole picture, 0 to 100): ${outside.map((n) => n.text).join(' | ')}`)
}
</script>

<template>
  <figure>
    <figcaption v-if="label" class="mb-4" :class="beside && 'text-center'"><Heading :level="2" class="!text-5xl">{{ label }}</Heading></figcaption>
    <div ref="root" class="relative">
      <div :style="margins"><Shot :src="src" :alt="alt" :crop="crop" @sized="sized" /></div>
      <svg class="pointer-events-none absolute inset-0 size-full overflow-visible" fill="currentColor" stroke="currentColor" stroke-width="0.3" stroke-linejoin="round" aria-hidden="true">
        <g v-for="(line, i) in lines" :key="i" :class="colour(notes[i])">
          <path data-pen="loop" :d="line.loop" />
          <path v-if="line.arrow" data-pen="arrow" :d="line.arrow" />
        </g>
      </svg>
      <template v-if="!beside">
        <span
          v-for="(one, i) in loops.slice(0, notes.length)"
          :key="i"
          class="page-pen pointer-events-none absolute grid size-5 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white text-xl leading-none"
          :class="colour(notes[i])"
          :style="{ left: one.left, top: one.top }"
          aria-hidden="true"
        >{{ i + 1 }}</span>
      </template>
      <ol ref="list" :class="beside ? !drawing && 'invisible' : 'mt-4 space-y-2'">
        <li
          v-for="(note, i) in notes"
          :key="i"
          class="page-pen text-6xl leading-[0.95]"
          :class="[colour(note), beside ? ['absolute w-max max-w-[184px] -rotate-[4deg] text-balance', drawing?.notes[i]?.side === 'left' ? 'text-right' : drawing?.notes[i]?.side !== 'right' && 'text-center'] : 'flex gap-3']"
          :style="beside ? { left: `${drawing?.notes[i]?.place.left ?? 0}px`, top: `${drawing?.notes[i]?.place.top ?? 0}px` } : undefined"
        ><span v-if="!beside" class="shrink-0">{{ i + 1 }}</span>{{ note.text }}</li>
      </ol>
    </div>
  </figure>
</template>
