<script setup lang="ts">
// An assistant's answer that shows where it comes from: source cards, then words that arrive as they are written, each
// claim with a chip naming its source. `live` plays it. On its own it is a card; in a Chat it has no frame.
import { computed, inject, onMounted, ref, watch } from 'vue'
import { useClipboard, useElementSize } from '@vueuse/core'
import { Button, HoverCard } from 'frappe-ui'
import { RouterLink } from 'vue-router'
import Mark from './Mark.vue'
import { read, still, useTimers, type Source } from './chat'
import { addStyles } from './styles'
import { tellGround, useGround, useSurface } from './surfaces'
const props = defineProps<{ text: string; question?: string; sources?: Source[]; related?: string[]; live?: boolean }>()
const emit = defineEmits<{ done: []; ask: [question: string]; again: [] }>()
addStyles()
const framed = !inject('sketch-ui-chat', false)
const ground = useGround()
const { drawn, card } = useSurface()
// Without a frame, what is shown under the answer stands on the page.
if (!framed) tellGround(computed(() => ground?.value))
const { after, clear } = useTimers()
const { copy, copied } = useClipboard()

const blocks = computed(() => read(props.text))
const total = computed(() => blocks.value.reduce((n, b) => n + b.words.length, 0))
const cards = computed(() => props.sources ?? [])
const found = ref(props.live ? 0 : 99)
const words = ref(props.live ? 0 : Infinity)
const phase = ref<'reading' | 'writing' | 'done' | 'stopped'>(props.live ? 'reading' : 'done')
const busy = computed(() => phase.value === 'reading' || phase.value === 'writing')
// The motion stays on a moment after the end, so the last words do not snap in.
const played = ref(!!props.live)
const label = computed(() => ({ reading: cards.value.length ? `Reading ${cards.value.length} source${cards.value.length > 1 ? 's' : ''}` : 'Reading', writing: 'Writing', done: 'Answer', stopped: 'Stopped' })[phase.value])

function finish(how: 'done' | 'stopped' = 'done') {
  clear()
  found.value = 99
  if (how === 'done') words.value = Infinity
  phase.value = how
  after(600, () => (played.value = false))
  emit('done')
}
function play() {
  clear()
  Object.assign(vote, { value: undefined })
  played.value = true
  if (still()) return finish()
  found.value = words.value = 0
  phase.value = 'reading'
  const write = () => {
    if (++words.value >= total.value) return finish()
    // A short breath at the end of a sentence.
    const said = blocks.value.flatMap((b) => b.words)[words.value - 1]?.text ?? ''
    after(/[.:?!]$/.test(said) ? 150 : 34, write)
  }
  const find = () => {
    if (found.value++ < Math.min(4, cards.value.length)) return after(170, find)
    after(cards.value.length ? 700 : 300, () => { phase.value = 'writing'; write() })
  }
  find()
}
const again = () => { emit('again'); play() }
onMounted(() => props.live && play())
watch(() => props.live, (live) => (live ? play() : busy.value && finish('stopped')))
defineExpose({ play, stop: () => finish('stopped') })

// Two or three source cards fit the row, and the rest wait behind a tile.
const row = ref<HTMLElement>()
const { width } = useElementSize(row)
const fit = computed(() => (width.value && width.value < 460 ? 2 : 3))
const all = ref(false)
const rest = computed(() => (all.value ? 0 : Math.max(0, cards.value.length - fit.value)))
const seen = computed(() => cards.value.map((s, i) => ({ ...s, i })).slice(0, all.value ? undefined : fit.value).filter((s) => s.i < found.value))
// Pointing at a chip lights its sources, and pointing at a source lights its chips.
const lit = ref<number[]>([])
const isLit = (ids: number[]) => ids.some((i) => lit.value.includes(i))
const cited = (ids: number[] = []) => ids.map((i) => cards.value[i]).filter(Boolean)

// The answer grows a line at a time, so its box glides to the new height.
const inner = ref<HTMLElement>()
const { height } = useElementSize(inner)
const vote = ref<'up' | 'down'>()
</script>

<template>
  <article :data-ground="framed ? drawn : undefined" class="min-w-0" :class="framed && ['rounded-6', card]" :aria-busy="busy">
    <div ref="row" :class="framed && 'px-4 pt-4'">
      <h2 v-if="question" class="mb-4 text-lg-semibold text-ink-gray-9">{{ question }}</h2>
      <ul v-if="cards.length" class="mb-4 grid gap-2" :style="{ gridTemplateColumns: `repeat(${fit},minmax(0,1fr))${rest ? ' 3.5rem' : ''}` }" aria-label="Sources">
        <li v-for="s in seen" :key="s.i" :class="played && 'ui-pop'" class="min-w-0">
          <component
            :is="s.to ? RouterLink : 'div'" :to="s.to" class="flex h-full flex-col rounded-5 px-2.5 pt-2.5 pb-2 transition-colors duration-200" :class="isLit([s.i]) ? 'bg-surface-gray-3' : 'bg-surface-gray-1'"
            @mouseenter="lit = [s.i]" @mouseleave="lit = []"
          >
            <span class="flex items-center gap-1.5 text-sm text-ink-gray-6">
              <Mark v-if="s.company" :company="s.company" size="sm" class="!size-3.5" /><span v-else :class="s.icon ?? 'lucide-file-text'" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
              <span class="truncate">{{ s.name }}</span><span class="ms-auto text-xs tabular-nums text-ink-gray-4">{{ s.i + 1 }}</span>
            </span>
            <span class="mt-2 line-clamp-2 text-p-sm-medium text-ink-gray-8">{{ s.title }}</span>
          </component>
        </li>
        <li v-if="rest && found > fit" :class="played && 'ui-pop'"><button type="button" class="flex h-full w-full flex-col justify-between rounded-5 px-2.5 pt-2.5 pb-2 text-start transition-colors hover:bg-surface-gray-2" :class="lit.some((i) => i >= fit) ? 'bg-surface-gray-3' : 'bg-surface-gray-1'" @click="all = true"><span class="text-base-medium text-ink-gray-8">+{{ rest }}</span><span class="text-sm text-ink-gray-5">more</span></button></li>
      </ul>
      <p v-if="framed" class="mb-2.5 flex items-center gap-2 text-sm"><span class="lucide-sparkles size-3.5 text-ink-blue-6" :class="busy && 'ui-pulse'" aria-hidden="true" /><span :key="label" :class="busy ? 'ui-sweep' : 'ui-in text-ink-gray-5'">{{ label }}</span></p>
    </div>

    <div class="overflow-hidden transition-[height] duration-300 ease-out motion-reduce:transition-none" :style="busy ? { height: `${height}px` } : undefined">
      <div ref="inner" class="flow-root pb-0.5 text-p-base text-ink-gray-8" :class="framed && 'px-4'">
        <template v-for="(b, n) in blocks" :key="n">
          <component
            :is="b.kind === 'h' ? 'h3' : 'p'" v-if="words > b.from" class="relative"
            :class="[n && (b.kind === 'h' ? 'mt-5' : b.kind === 'p' ? 'mt-3' : 'mt-2'), b.kind === 'h' && 'text-lg-semibold text-ink-gray-9', (b.kind === 'li' || b.kind === 'ol') && 'ps-5']"
          >
            <span v-if="b.kind === 'li'" class="absolute start-1.5 top-[0.65em] size-1 rounded-full bg-surface-gray-5" aria-hidden="true" />
            <span v-else-if="b.kind === 'ol'" class="absolute start-0 tabular-nums text-ink-gray-5" aria-hidden="true">{{ blocks.slice(0, n + 1).filter((x, i) => x.kind === 'ol' && blocks.slice(i, n).every((y) => y.kind === 'ol')).length }}.</span>
            <template v-for="(w, i) in b.words" :key="i">
              <template v-if="words > b.from + i">
                <template v-if="w.cites && cited(w.cites).length">{{ ' ' }}<span class="whitespace-nowrap"><HoverCard :hover-delay="150" :leave-delay="80" align="center" side="top">
                  <template #trigger>
                    <component
                      :is="cited(w.cites)[0].to ? RouterLink : 'button'" v-bind="cited(w.cites)[0].to ? { to: cited(w.cites)[0].to } : { type: 'button' }"
                      class="inline-flex h-[18px] items-center gap-1 rounded-3 px-1.5 align-[1px] text-xs text-ink-gray-7 no-underline transition-colors" :class="[isLit(w.cites) ? 'bg-surface-gray-4' : 'bg-surface-gray-2', played && 'ui-pop']"
                      :aria-label="`Source: ${cited(w.cites).map((s) => s.title).join(', ')}`" @mouseenter="lit = w.cites" @mouseleave="lit = []" @focus="lit = w.cites" @blur="lit = []"
                    >{{ cited(w.cites)[0].name }}<span v-if="w.cites.length > 1" class="text-ink-gray-5">+{{ w.cites.length - 1 }}</span></component>
                  </template>
                  <ul class="w-64 space-y-3 p-3">
                    <li v-for="s in cited(w.cites)" :key="s.title" class="flex gap-2.5"><Mark :company="s.company" :icon="s.icon ?? 'lucide-file-text'" /><span class="min-w-0"><span class="block text-sm text-ink-gray-5">{{ s.name }}</span><span class="mt-1 block text-p-sm-medium text-ink-gray-8">{{ s.title }}</span></span></li>
                  </ul>
                </HoverCard>{{ w.text }}</span></template>
                <span v-else :class="[w.bold && 'font-semibold text-ink-gray-9', played && 'ui-word']" class="whitespace-pre-wrap">{{ i ? w.text : w.text.trimStart() }}</span>
              </template>
            </template>
            <span v-if="phase === 'writing' && words <= b.from + b.words.length" class="ui-pulse ms-1.5 inline-block size-2 rounded-full bg-surface-gray-5 align-middle" aria-hidden="true" />
          </component>
        </template>
      </div>
    </div>

    <div v-if="$slots.default && !busy" class="mt-4" :class="[framed && 'px-4', played && 'ui-in']"><slot /></div>
    <div v-if="framed || !busy" class="flex items-center gap-0.5" :class="[framed ? 'px-2.5 pt-3 pb-2.5' : '-ms-1.5 mt-2', played && !busy && 'ui-in']">
      <Button v-if="busy" variant="ghost" label="Stop" @click="finish('stopped')"><template #prefix><span class="size-2.5 rounded-[2px] bg-current" aria-hidden="true" /></template></Button>
      <template v-else>
        <Button variant="ghost" :icon="copied ? 'lucide-check' : 'lucide-copy'" :tooltip="copied ? 'Copied' : 'Copy'" label="Copy" @click="copy(text.replace(/\*\*|\s*\[[\d, ]+\]/g, ''))" />
        <Button variant="ghost" icon="lucide-rotate-cw" tooltip="Try again" label="Try again" @click="again" />
        <Button variant="ghost" icon="lucide-thumbs-up" tooltip="Good answer" label="Good answer" :aria-pressed="vote === 'up'" :class="vote === 'up' && '!bg-surface-gray-3 !text-ink-gray-9'" @click="vote = vote === 'up' ? undefined : 'up'" />
        <Button variant="ghost" icon="lucide-thumbs-down" tooltip="Bad answer" label="Bad answer" :aria-pressed="vote === 'down'" :class="vote === 'down' && '!bg-surface-gray-3 !text-ink-gray-9'" @click="vote = vote === 'down' ? undefined : 'down'" />
      </template>
    </div>
    <div v-if="related?.length && phase === 'done'" :class="[framed ? 'px-4 pb-2' : 'mt-3', played && 'ui-in']">
      <p class="pb-2 text-sm text-ink-gray-5">Related</p>
      <button v-for="q in related" :key="q" type="button" class="group flex min-h-10 w-full items-center gap-3 border-t border-outline-gray-1 py-2 text-start text-base text-ink-gray-7 hover:text-ink-gray-9" @click="emit('ask', q)"><span class="flex-1">{{ q }}</span><span class="lucide-arrow-right size-4 text-ink-gray-4 transition-transform group-hover:translate-x-0.5 group-hover:text-ink-gray-7" aria-hidden="true" /></button>
    </div>
  </article>
</template>
