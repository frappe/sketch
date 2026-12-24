<script setup lang="ts">
// The box you ask an assistant from: an outlined writing area with a gray tray under it. The toolbar shows only what you
// pass: `modes` (how much it may do on its own), `voice`; the tray holds `scope`, `models` and `apps`.
import { computed, h, nextTick, ref, watch } from 'vue'
import { Button, Dropdown, Textarea } from 'frappe-ui'
import Mark from './Mark.vue'
import { useTimers } from './chat'
import { addStyles } from './styles'
type Pick = { label: string; text?: string; icon?: string; company?: string; tone?: 'red' }
const props = withDefaults(defineProps<{
  placeholder?: string
  /** The assistant is answering: Send turns into Stop. */
  busy?: boolean
  /** More for the plus menu, under "Attach files". */
  add?: { label: string; icon?: string; description?: string; onClick?: () => void }[]
  modes?: Pick[]; models?: Pick[]
  scope?: { label: string; icon?: string; options: string[] }
  apps?: { name: string; company?: string; icon?: string; on?: boolean }[]
  /** Shows the microphone. The words a sample recording hears. */
  voice?: string
}>(), { placeholder: 'Ask anything' })
const emit = defineEmits<{ send: [text: string, files: string[]]; stop: [] }>()
const text = defineModel<string>({ default: '' })
const mode = defineModel<string>('mode'), model = defineModel<string>('model'), within = defineModel<string>('scope-value')
addStyles()

const picked = (list: Pick[] | undefined, value?: string) => list?.find((o) => o.label === value) ?? list?.[0]
const nowMode = computed(() => picked(props.modes, mode.value)), nowModel = computed(() => picked(props.models, model.value))
const tick = { suffix: ({ selected }: any) => (selected ? h('span', { class: 'lucide-check size-4 shrink-0 text-ink-gray-7' }) : null) }
const menu = (list: Pick[], now: Pick | undefined, set: (label: string) => void) => list.map((o) => ({
  label: o.label, description: o.text, icon: o.icon, theme: o.tone, selected: o === now, onClick: () => set(o.label),
  slots: { ...tick, ...(o.company && { prefix: () => h(Mark, { company: o.company, size: 'sm', class: '!size-4' }) }) },
}))

const files = ref<string[]>([])
const file = ref<HTMLInputElement>()
const plus = computed(() => [{ label: 'Attach files', icon: 'lucide-paperclip', onClick: () => file.value?.click() }, ...(props.add ?? [])])
function attach() {
  files.value.push(...[...(file.value?.files ?? [])].map((f) => f.name))
  if (file.value) file.value.value = ''
}

const on = ref<Record<string, boolean>>({})
watch(() => props.apps, (apps) => apps?.forEach((a) => (on.value[a.name] ??= a.on ?? true)), { immediate: true })
const appMenu = computed(() => (props.apps ?? []).map((a) => ({
  label: a.name, icon: a.icon, switch: true as const, switchValue: on.value[a.name], onClick: (v: boolean) => { on.value[a.name] = v },
  slots: a.company ? { prefix: () => h(Mark, { company: a.company, size: 'sm', class: '!size-4' }) } : undefined,
})))
const scopes = computed<Pick[]>(() => (props.scope ? [props.scope.label, ...props.scope.options].map((label) => ({ label, icon: props.scope!.icon ?? 'lucide-folder' })) : []))
const nowScope = computed(() => picked(scopes.value, within.value))

const recording = ref(false)
// The box grows with what is typed, up to eight lines.
const area = ref<any>()
const focus = () => nextTick(() => area.value?.focus())
watch([text, recording], () => {
  const el = area.value?.inputElement as HTMLTextAreaElement | undefined
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 176)}px`
}, { flush: 'post' })
function send() {
  if (props.busy || (!text.value.trim() && !files.value.length)) return
  emit('send', text.value.trim(), files.value)
  text.value = ''
  files.value = []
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
  <div class="w-full min-w-0">
    <div class="relative z-[1] cursor-text overflow-hidden rounded-7 border border-outline-gray-2 bg-surface-base transition-colors focus-within:border-outline-gray-3" @click.self="focus">
      <div v-if="files.length" class="flex flex-wrap gap-2 px-3 pt-3">
        <span v-for="(f, i) in files" :key="i" class="ui-pop flex h-7 max-w-52 items-center gap-1.5 rounded-4 bg-surface-gray-2 ps-2 pe-1 text-sm text-ink-gray-8"><span class="lucide-file-text size-3.5 shrink-0 text-ink-gray-6" aria-hidden="true" /><span class="truncate">{{ f }}</span><button type="button" class="grid size-5 shrink-0 place-items-center rounded-3 text-ink-gray-5 hover:bg-surface-gray-3 hover:text-ink-gray-8" :aria-label="`Remove ${f}`" @click="files.splice(i, 1)"><span class="lucide-x size-3.5" aria-hidden="true" /></button></span>
      </div>
      <p v-if="recording" class="min-h-[3.75rem] px-4 pt-3.5 text-p-base" aria-live="polite">
        <span v-if="text" class="text-ink-gray-8">{{ text }} </span><span v-if="!heard" class="text-ink-gray-4">Listening</span>
        <span v-for="(w, i) in said.slice(0, heard)" :key="i" class="ui-word whitespace-pre-wrap transition-colors duration-300" :class="i < heard - 2 || heard > said.length ? 'text-ink-gray-8' : 'text-ink-gray-4'">{{ `${w} ` }}</span>
      </p>
      <Textarea
        v-else ref="area" v-model="text" variant="ghost" :rows="2" :placeholder="placeholder" aria-label="Message"
        class="max-h-44 min-h-[3.75rem] resize-none !rounded-none !bg-transparent !px-4 !pt-3.5 !pb-0 !text-p-base !shadow-none" @keydown="onKey"
      />
      <div class="flex h-12 items-center gap-1 px-2">
        <template v-if="recording">
          <Button variant="ghost" icon="lucide-x" tooltip="Discard" label="Discard recording" @click="stopRecording(false)" />
          <span class="flex h-5 min-w-0 flex-1 items-center justify-end gap-[3px] overflow-hidden px-2" aria-hidden="true"><span v-for="(v, i) in trace" :key="i" class="w-[3px] shrink-0 rounded-full transition-[height] duration-100" :class="v ? 'bg-surface-gray-7' : 'bg-surface-gray-4'" :style="{ height: `${3 + v * 15}px` }" /></span>
          <Button variant="solid" icon="lucide-check" tooltip="Use it" label="Use recording" class="!rounded-full" @click="stopRecording(true)" />
        </template>
        <template v-else>
          <Dropdown :options="plus" side="top"><Button variant="ghost" icon="lucide-plus" label="Add" /></Dropdown>
          <input ref="file" type="file" multiple class="hidden" tabindex="-1" @change="attach" />
          <Dropdown v-if="modes?.length" :options="menu(modes, nowMode, (v) => (mode = v))" side="top">
            <Button variant="ghost" :aria-label="`Mode: ${nowMode?.label}`"><span :key="nowMode?.label" class="ui-swap flex items-center gap-2" :class="nowMode?.tone === 'red' ? 'text-ink-red-6' : 'text-ink-gray-6'"><span v-if="nowMode?.icon" :class="nowMode.icon" class="size-4" aria-hidden="true" /><span class="max-sm:sr-only">{{ nowMode?.label }}</span></span></Button>
          </Dropdown>
          <slot name="toolbar" />
          <span class="ms-auto flex items-center gap-1">
            <Button v-if="voice" variant="ghost" icon="lucide-mic" tooltip="Dictate" label="Dictate" @click="record" />
            <Button
              :variant="busy || text.trim() || files.length ? 'solid' : 'subtle'" :disabled="!busy && !text.trim() && !files.length" :label="busy ? 'Stop' : 'Send'" class="!rounded-full"
              @click="busy ? emit('stop') : send()"
            ><template #icon><span :key="String(!!busy)" class="ui-swap" :class="busy ? 'size-2.5 rounded-[2px] bg-current' : 'lucide-arrow-up size-4'" /></template></Button>
          </span>
        </template>
      </div>
    </div>
    <div v-if="scope || models?.length || apps?.length" class="-mt-5 flex h-[3.75rem] items-center gap-1 rounded-b-7 bg-surface-gray-2 px-2 pt-5">
      <Dropdown v-if="scope" :options="menu(scopes, nowScope, (v) => (within = v))" side="top"><Button variant="ghost" class="min-w-0"><span :key="within ?? ''" class="ui-swap flex min-w-0 items-center gap-2 text-ink-gray-6"><span :class="scope.icon ?? 'lucide-folder'" class="size-4 shrink-0" aria-hidden="true" /><span class="truncate">{{ nowScope?.label }}</span></span></Button></Dropdown>
      <Dropdown v-if="models?.length" :options="menu(models, nowModel, (v) => (model = v))" side="top"><Button variant="ghost" class="shrink-0" :aria-label="`Model: ${nowModel?.label}`"><span :key="nowModel?.label" class="ui-swap flex items-center gap-2 text-ink-gray-6"><span v-if="nowModel?.icon" :class="nowModel.icon" class="size-4 shrink-0" aria-hidden="true" />{{ nowModel?.label }}</span></Button></Dropdown>
      <span v-if="apps?.length" class="ms-auto"><Dropdown :options="appMenu" side="top" align="end"><Button variant="ghost"><span class="flex items-center gap-2 text-ink-gray-6"><span class="max-sm:sr-only">Connected</span><span class="flex gap-1.5"><template v-for="a in apps" :key="a.name"><Mark v-if="a.company" :company="a.company" size="sm" class="!size-4 transition" :class="!on[a.name] && 'opacity-40 grayscale'" /><span v-else :class="[a.icon ?? 'lucide-plug', !on[a.name] && 'opacity-35']" class="size-4 transition-opacity" aria-hidden="true" /></template></span></span></Button></Dropdown></span>
    </div>
  </div>
</template>
