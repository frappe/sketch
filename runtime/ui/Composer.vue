<script setup lang="ts">
// The box you ask an assistant from: an outlined writing area. It shows only what you pass: `modes` (how much it may do
// on its own), `models`, `voice`; with a `scope`, a gray tray under it holds the scope and the models. `compact` is one
// line high until the text needs more.
import { computed, h, nextTick, onMounted, ref, watch } from 'vue'
import { createReusableTemplate } from '@vueuse/core'
import { Button, Dropdown, Textarea } from 'frappe-ui'
import Attachment from './Attachment.vue'
import Mark from './Mark.vue'
import Quote from './Quote.vue'
import { attached, useTimers, type Attached } from './chat'
type Pick = { label: string; text?: string; icon?: string; company?: string; tone?: 'red' }
const props = withDefaults(defineProps<{
  placeholder?: string
  /** One line high, for a side panel or a thread. It grows with the text. */
  compact?: boolean
  /** The assistant is answering: Send turns into Stop. */
  busy?: boolean
  /** More for the plus menu, under "Attach files". */
  add?: { label: string; icon?: string; description?: string; onClick?: () => void }[]
  modes?: Pick[]; models?: Pick[]
  scope?: { label: string; icon?: string; options: string[] }
  /** Shows the microphone. The words a sample recording hears. */
  voice?: string
}>(), { placeholder: 'Ask anything' })
const emit = defineEmits<{ send: [text: string, files: Attached[], quotes: string[]]; stop: [] }>()
const text = defineModel<string>({ default: '' })
/** The parts of the chat being replied to. */
const quotes = defineModel<string[]>('quotes', { default: () => [] })
const files = defineModel<Attached[]>('files', { default: () => [] })
const [ModelMenu, ModelPicker] = createReusableTemplate()
const mode = defineModel<string>('mode'), model = defineModel<string>('model'), within = defineModel<string>('scope-value')

const picked = (list: Pick[] | undefined, value?: string) => list?.find((o) => o.label === value) ?? list?.[0]
const nowMode = computed(() => picked(props.modes, mode.value)), nowModel = computed(() => picked(props.models, model.value))
const tick = { suffix: ({ selected }: any) => (selected ? h('span', { class: 'lucide-check size-4 shrink-0 text-ink-gray-7' }) : null) }
const menu = (list: Pick[], now: Pick | undefined, set: (label: string) => void) => list.map((o) => ({
  label: o.label, description: o.text, icon: o.icon, theme: o.tone, selected: o === now, onClick: () => set(o.label),
  slots: { ...tick, ...(o.company && { prefix: () => h(Mark, { company: o.company, size: 'sm', class: '!size-4' }) }) },
}))

const file = ref<HTMLInputElement>()
const plus = computed(() => [{ label: 'Attach files', icon: 'lucide-paperclip', onClick: () => file.value?.click() }, ...(props.add ?? [])])
function attach() {
  const size = (n: number) => (n < 1e6 ? `${Math.max(1, Math.round(n / 1e3))} KB` : `${(n / 1e6).toFixed(1)} MB`)
  files.value = [...files.value, ...[...(file.value?.files ?? [])].map((f) => ({ name: f.name, size: size(f.size), url: f.type.startsWith('image/') ? URL.createObjectURL(f) : undefined }))]
  focus()
  if (file.value) file.value.value = ''
}

const without = <T>(list: T[], at: number) => list.filter((_, i) => i !== at)

const scopes = computed<Pick[]>(() => (props.scope ? [props.scope.label, ...props.scope.options].map((label) => ({ label, icon: props.scope!.icon ?? 'lucide-folder' })) : []))
const nowScope = computed(() => picked(scopes.value, within.value))

const recording = ref(false)
// The box grows with what is typed, up to eight lines. A compact one gives a second line the full width, with the
// buttons under it, and goes back to one line when the text is shorter than when it had to.
const area = ref<any>()
const wrapped = ref(0)
const line = computed(() => props.compact && !wrapped.value)
const focus = () => nextTick(() => area.value?.focus())
function fit() {
  const el = area.value?.inputElement as HTMLTextAreaElement | undefined
  if (!el) return
  el.style.height = 'auto'
  // Only text can wrap it: a long placeholder has no length to come back from, and would be measured for ever.
  if (line.value && text.value && el.scrollHeight > 36) wrapped.value = text.value.length
  else if (wrapped.value && text.value.length < wrapped.value) wrapped.value = 0
  else return void (el.style.height = `${Math.min(el.scrollHeight, 176)}px`)
  nextTick(fit)
}
watch([text, recording], fit, { flush: 'post' })
onMounted(fit)
function send() {
  if (props.busy || (!text.value.trim() && !files.value.length)) return
  emit('send', text.value.trim(), files.value, quotes.value)
  text.value = ''
  files.value = []
  quotes.value = []
}
const onKey = (e: KeyboardEvent) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send() } }

// A recording: the sound as a row of dots that moves, and the words, gray until they are sure.
const { after, clear } = useTimers()
const trace = ref<number[]>([]), heard = ref(0)
const said = computed(() => props.voice?.split(' ') ?? [])
function record() {
  recording.value = true
  heard.value = 0
  trace.value = Array(36).fill(0)
  const hear = () => {
    const talking = heard.value < said.value.length
    trace.value = [...trace.value.slice(1), talking ? Math.random() : 0]
    after(80, hear)
  }
  const word = () => { if (heard.value++ < said.value.length) after(260, word) }
  hear()
  after(500, word)
}
function stopRecording(keep: boolean) {
  clear()
  recording.value = false
  if (keep) text.value = [text.value, said.value.slice(0, heard.value).join(' ')].filter(Boolean).join(' ')
  focus()
}
defineExpose({ focus })
</script>

<template>
  <ModelMenu>
    <Dropdown :options="menu(models!, nowModel, (v) => (model = v))" side="top" align="end"><Button variant="ghost" icon-right="lucide-chevron-down" class="!text-ink-gray-6" :aria-label="`Model: ${nowModel?.label}`"><span :key="nowModel?.label" class="ui-swap flex items-center gap-2 text-ink-gray-6"><span v-if="nowModel?.icon" :class="nowModel.icon" class="size-4 shrink-0" aria-hidden="true" /><span :class="compact && 'max-sm:sr-only'">{{ nowModel?.label }}</span></span></Button></Dropdown>
  </ModelMenu>
  <div class="w-full min-w-0">
    <div class="relative z-[1] cursor-text overflow-hidden rounded-7 border border-outline-gray-1 bg-surface-base transition-colors focus-within:border-outline-gray-2" @click.self="focus">
      <Quote v-if="quotes.length" :quotes="quotes" removable class="mx-2 mt-2" @remove="(at) => { quotes = without(quotes, at); focus() }" />
      <div v-if="files.length" class="flex max-h-26 flex-wrap gap-1.5 overflow-y-auto px-2 pt-2">
        <Attachment v-for="(f, i) in files.map(attached)" :key="f.name + i" v-bind="f" removable class="ui-pop" @remove="() => { files = without(files, i); focus() }" />
      </div>
      <div class="grid" :class="line ? 'grid-cols-[auto_minmax(0,1fr)_auto] items-end p-2' : 'grid-cols-[minmax(0,1fr)_auto]'">
        <p v-if="recording" class="text-p-base" :class="line ? 'px-2 pt-[3px] pb-1' : ['col-span-2 px-4 pt-3.5', !compact && 'min-h-15']" aria-live="polite">
          <span v-if="text" class="text-ink-gray-8">{{ text }} </span><span v-if="!heard" class="text-ink-gray-4">Listening</span>
          <span v-for="(w, i) in said.slice(0, heard)" :key="i" class="ui-word whitespace-pre-wrap transition-colors duration-300" :class="i < heard - 2 || heard > said.length ? 'text-ink-gray-8' : 'text-ink-gray-4'">{{ `${w} ` }}</span>
        </p>
        <div v-else class="flex min-w-0 [&>*]:w-full" :class="!line && 'col-span-2'">
          <Textarea
            ref="area" v-model="text" variant="ghost" :rows="compact ? 1 : 2" :placeholder="placeholder" aria-label="Message" @keydown="onKey"
            class="max-h-44 resize-none !rounded-none !bg-transparent !text-p-base !shadow-none" :class="line ? '!h-7 !min-h-7 !px-2 !pt-[3px] !pb-1' : ['!px-4 !pt-3.5 !pb-0', compact ? '!min-h-0' : 'min-h-15']"
          />
        </div>
        <div class="flex items-center gap-1" :class="line ? '-order-1' : 'h-12 min-w-0 ps-2'">
          <Button v-if="recording" variant="ghost" icon="lucide-x" tooltip="Discard" label="Discard recording" @click="stopRecording(false)" />
          <template v-else>
            <Dropdown :options="plus" side="top"><Button variant="ghost" icon="lucide-plus" label="Add" /></Dropdown>
            <input ref="file" type="file" multiple class="hidden" tabindex="-1" @change="attach" />
            <Dropdown v-if="modes?.length" :options="menu(modes, nowMode, (v) => (mode = v))" side="top">
              <Button variant="ghost" :aria-label="`Mode: ${nowMode?.label}`"><span :key="nowMode?.label" class="ui-swap flex items-center gap-2" :class="nowMode?.tone === 'red' ? 'text-ink-red-6' : 'text-ink-gray-6'"><span v-if="nowMode?.icon" :class="nowMode.icon" class="size-4" aria-hidden="true" /><span :class="compact ? 'sr-only' : 'max-sm:sr-only'">{{ nowMode?.label }}</span></span></Button>
            </Dropdown>
            <slot name="toolbar" />
          </template>
        </div>
        <div class="flex items-center gap-1" :class="!line && 'h-12 pe-2'">
          <template v-if="recording">
            <span class="flex h-5 items-center gap-[3px] px-2" aria-hidden="true"><span v-for="(v, i) in line ? trace.slice(-14) : trace" :key="i" class="w-[3px] shrink-0 rounded-full transition-[height] duration-100" :class="v ? 'bg-surface-gray-7' : 'bg-surface-gray-4'" :style="{ height: `${3 + v * 15}px` }" /></span>
            <Button variant="solid" icon="lucide-check" tooltip="Use it" label="Use recording" class="!rounded-full" @click="stopRecording(true)" />
          </template>
          <template v-else>
            <ModelPicker v-if="models?.length && !scope" />
            <Button v-if="voice" variant="ghost" icon="lucide-mic" tooltip="Dictate" label="Dictate" @click="record" />
            <Button
              :variant="busy || text.trim() || files.length ? 'solid' : 'subtle'" :disabled="!busy && !text.trim() && !files.length" :label="busy ? 'Stop' : 'Send'" class="!rounded-full"
              @click="busy ? emit('stop') : send()"
            ><template #icon><span :key="String(!!busy)" class="ui-swap" :class="busy ? 'size-2.5 rounded-[2px] bg-current' : 'lucide-arrow-up size-4'" /></template></Button>
          </template>
        </div>
      </div>
    </div>
    <div v-if="scope" class="-mt-5 flex h-15 items-center justify-between gap-3 rounded-b-7 bg-surface-gray-2 px-2 pt-5">
      <Dropdown :options="menu(scopes, nowScope, (v) => (within = v))" side="top"><Button variant="ghost" class="min-w-0"><span :key="within ?? ''" class="ui-swap flex min-w-0 items-center gap-2 text-ink-gray-6"><span :class="scope.icon ?? 'lucide-folder'" class="size-4 shrink-0" aria-hidden="true" /><span class="truncate">{{ nowScope?.label }}</span></span></Button></Dropdown>
      <ModelPicker v-if="models?.length" />
    </div>
  </div>
</template>
