<script setup lang="ts">
// A whole conversation with an assistant. Empty, it opens on a greeting with the composer in the middle; the first
// question sends the composer to the foot. `answer` returns the reply to a question, and the chat plays it: the
// thinking, then the words. Goes in `<Page fill>`, or in a side column.
import { computed, nextTick, provide, ref, shallowRef, toRaw, watch } from 'vue'
import { useEventListener, useResizeObserver } from '@vueuse/core'
import { Button } from 'frappe-ui'
import Answer from './Answer.vue'
import Attachment from './Attachment.vue'
import Composer from './Composer.vue'
import Quote from './Quote.vue'
import Thinking from './Thinking.vue'
import { attached, type Attached, type Mine, type Reply } from './chat'
import { addStyles } from './styles'
import { tellGround, useGround, useSurface } from './surfaces'
const props = withDefaults(defineProps<{
  /** The reply to a question. `sent` has the parts of the chat it replies to and its files. */
  answer: (question: string, sent: { quotes: string[]; files: Attached[] }) => Reply
  title?: string; sub?: string
  suggestions?: { label: string; text?: string; icon?: string }[]
  /** Props for the Composer. */
  composer?: Record<string, any>
}>(), { title: 'What can I help with?' })
/** A string is what the person asked, an object is a reply. */
const messages = defineModel<(string | Mine | Reply)[]>('messages', { default: () => [] })
provide('sketch-ui-chat', true)
addStyles()
const ground = useGround()
const { card, hover } = useSurface()
// The chat itself has no frame, so its messages stand on the page.
tellGround(computed(() => ground?.value))

const mine = (m: string | Mine | Reply): Mine | undefined => (typeof m === 'string' ? { me: m } : 'me' in m ? (m as Mine) : undefined)
const empty = computed(() => !messages.value.length)
// The reply being played: its place in the list, and whether it is still thinking.
const at = ref(-1), thinking = ref(false)
// Replies stopped before they had words.
const halted = shallowRef<unknown[]>([])
const scroller = ref<HTMLElement>(), list = ref<HTMLElement>(), box = ref<any>()
let follow = true, last = 0
const down = ref(false)
const toEnd = (smooth = false) => scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: smooth ? 'smooth' : 'instant' })
// The composer growing takes height from the list, so both are watched.
useResizeObserver([list, scroller], () => follow && toEnd())
function onScroll() {
  const el = scroller.value!
  // Only the person going up stops it: a reply can grow past the edge before the page has caught up.
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 48) follow = true
  else if (el.scrollTop < last) follow = false
  last = el.scrollTop
  down.value = !follow
}

function ask(text: string, files: Attached[] = [], quotes: string[] = []) {
  if (at.value >= 0) return
  // A copy, so the same reply given twice is still two messages.
  const reply = { ...props.answer(text, { quotes, files }) }
  // The page may hold the list, and then it only changes here after the next tick.
  at.value = messages.value.length + 1
  messages.value = [...messages.value, files.length || quotes.length ? { me: text, files, quotes } : text, reply]
  thinking.value = !!reply.steps?.length
  follow = true
  nextTick(() => toEnd())
}
function stop() {
  if (thinking.value) halted.value = [...halted.value, toRaw(messages.value[at.value])]
  at.value = -1
  thinking.value = false
}
const isHalted = (m: unknown) => halted.value.includes(toRaw(m))

// Words selected in a message can be put in the composer, to reply to them. More can be added before sending.
const picked = ref<{ text: string; left: number; top: number }>()
const quotes = ref<string[]>([])
let held = false
function pick() {
  picked.value = undefined
  const now = getSelection(), box = list.value?.getBoundingClientRect()
  const said = (node: Node | null | undefined) => (node instanceof Element ? node : node?.parentElement)?.closest('[data-said]')
  const text = now?.toString().replace(/\s+/g, ' ').replace(/ (?=[.,;:!?])/g, '').trim()
  if (!now || !text || !box || !list.value!.contains(said(now.anchorNode) ?? null) || !said(now.focusNode)) return
  const lines = [...now.getRangeAt(0).getClientRects()].filter((r) => r.width > 1)
  if (!lines.length) return
  // Over the first line, or under the last when the first is out of sight.
  const over = lines[0].top - 44 > scroller.value!.getBoundingClientRect().top
  const at = over ? lines[0] : lines[lines.length - 1]
  const row = lines.filter((r) => Math.abs(r.top - at.top) < 8)
  const middle = (Math.min(...row.map((r) => r.left)) + Math.max(...row.map((r) => r.right))) / 2
  picked.value = { text, left: Math.min(Math.max(middle - box.left, 44), box.width - 44), top: (over ? at.top - 36 : at.bottom + 8) - box.top }
}
useEventListener(document, 'pointerdown', () => { held = true })
useEventListener(document, ['pointerup', 'pointercancel'], () => { held = false; setTimeout(pick) })
useEventListener(document, 'selectionchange', () => { if (!held) pick() })
function reply() {
  if (picked.value && !quotes.value.includes(picked.value.text)) quotes.value = [...quotes.value, picked.value.text]
  getSelection()?.removeAllRanges()
  picked.value = undefined
  box.value?.focus()
}
// The page starts a new chat by emptying the list, even in the middle of a reply.
watch(empty, (is) => is && stop())
defineExpose({ ask })
</script>

<template>
  <div class="flex h-full min-h-0 w-full flex-1 flex-col" data-chat>
    <div ref="scroller" class="relative min-h-0 flex-1" :class="!empty && 'overflow-y-auto'" @scroll.passive="onScroll">
      <div v-if="!empty" ref="list" class="relative mx-auto w-full max-w-[44rem] px-1 pt-4 pb-8" role="log">
        <Button v-if="picked" label="Reply" icon-left="lucide-corner-down-right" variant="outline" class="ui-in !absolute z-[2] -translate-x-1/2 shadow-md" :style="{ left: `${picked.left}px`, top: `${picked.top}px` }" @pointerdown.stop.prevent @mousedown.prevent @pointerup.stop @click="reply" />
        <div class="space-y-6">
        <template v-for="(m, i) in messages" :key="i">
          <div v-if="mine(m)" class="flex flex-col items-end gap-2 pt-2" :class="i >= at - 1 && at >= 0 && 'ui-in'">
            <Quote v-if="mine(m)!.quotes?.length" :quotes="mine(m)!.quotes!" class="max-w-[85%]" />
            <div v-if="mine(m)!.files?.length" class="flex max-w-[85%] flex-wrap justify-end gap-1.5"><Attachment v-for="f in mine(m)!.files!.map(attached)" :key="f.name" v-bind="f" /></div>
            <p v-if="mine(m)!.me" data-said class="max-w-[85%] whitespace-pre-line rounded-7 rounded-ee-2 bg-surface-gray-2 px-3.5 py-2 text-p-base text-ink-gray-9">{{ mine(m)!.me }}</p>
          </div>
          <div v-else class="space-y-4">
            <Thinking v-if="(m as Reply).steps?.length" :steps="(m as Reply).steps!" :seconds="i === at ? undefined : (m as Reply).seconds" :live="i === at && thinking" :halted="isHalted(m)" folds @done="thinking = false" />
            <Answer v-if="(i !== at || !thinking) && !isHalted(m)" :text="(m as Reply).text" :sources="(m as Reply).sources" :related="i === messages.length - 1 ? (m as Reply).related : undefined" :live="i === at" @done="i === at && (at = -1)" @ask="ask">
              <template v-if="$slots.result" #default><slot name="result" :reply="m as Reply" /></template>
            </Answer>
          </div>
        </template>
        </div>
      </div>
    </div>

    <div class="relative mx-auto w-full max-w-[44rem] shrink-0" :class="empty ? 'pb-3' : 'pb-3 sm:pb-5'">
      <Button v-if="down && !empty" icon="lucide-arrow-down" label="Go to the latest" variant="outline" class="ui-in !absolute -top-11 start-1/2 z-[1] -ms-4 !rounded-full shadow-sm" @click="toEnd(true)" />
      <div v-if="empty" class="pb-7 text-center"><slot name="greeting"><h1 class="text-3xl-semibold text-ink-gray-9">{{ title }}</h1><p v-if="sub" class="mt-2.5 text-p-base text-ink-gray-6">{{ sub }}</p></slot></div>
      <Composer ref="box" v-model:quotes="quotes" v-bind="composer" :busy="at >= 0" @send="ask" @stop="stop" />
    </div>
    <div class="min-h-0 transition-[flex-grow] duration-500 ease-out motion-reduce:transition-none" :class="empty ? 'grow-[1.7]' : 'grow-0'" style="flex-basis: 0">
      <ul v-if="empty && suggestions?.length" class="mx-auto grid w-full max-w-[44rem] gap-2 pt-1" :class="suggestions.length > 2 && suggestions.length !== 4 ? 'sm:grid-cols-3' : 'sm:grid-cols-2'">
        <li v-for="s in suggestions" :key="s.label">
          <Button variant="ghost" class="!h-full w-full !justify-start !gap-2.5 !rounded-6 !p-3 text-start sm:flex-col sm:!items-start [&>span:last-child]:whitespace-normal" :class="[card, hover]" @click="ask(s.text ?? s.label)">
            <template #prefix><span :class="s.icon ?? 'lucide-message-circle'" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" /></template>
            <span class="line-clamp-2 text-p-base text-ink-gray-7">{{ s.label }}</span>
          </Button>
        </li>
      </ul>
    </div>
  </div>
</template>
