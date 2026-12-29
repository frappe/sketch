<script setup lang="ts">
// An assistant at work: what it is doing, step by step, with the sources it opens. `live` plays it; without it the steps
// are done. The head folds the steps away.
import { computed, onMounted, ref, watch } from 'vue'
import { useIntervalFn } from '@vueuse/core'
import { Badge, Button } from 'frappe-ui'
import Mark from './Mark.vue'
import Sparkle from './Sparkle.vue'
import { useTimers, type Step } from './chat'
const props = defineProps<{ steps: Step[]; live?: boolean; seconds?: number; /** Folds itself when it is done, as in a chat. */ folds?: boolean; /** The person pressed Stop. */ halted?: boolean }>()
const emit = defineEmits<{ done: [] }>()
const { after, clear } = useTimers()
const at = ref(props.live ? 0 : props.steps.length)
const busy = computed(() => !done.value && !props.halted)
const done = computed(() => at.value >= props.steps.length)
const open = ref(!!props.live || !props.folds)
const spent = ref(0)
const clock = useIntervalFn(() => spent.value++, 1000, { immediate: false })
const worked = computed(() => props.seconds ?? Math.max(1, spent.value))

function step() {
  const now = props.steps[at.value]
  if (!now) {
    clock.pause()
    after(props.folds ? 350 : 0, () => { if (props.folds) open.value = false; emit('done') })
    return
  }
  after(1300 + (now.sources?.length ?? 0) * 220, () => { at.value++; step() })
}
function play() { clear(); at.value = 0; spent.value = 0; open.value = true; clock.resume(); step() }
onMounted(() => props.live && play())
watch(() => props.live, (live) => {
  if (live) return play()
  clear()
  clock.pause()
  if (!props.halted) at.value = props.steps.length
  else if (props.folds) open.value = false
})
// Another reply in the same place: its steps are all done too.
watch(() => props.steps, () => { if (!props.live && !props.halted) at.value = props.steps.length })
const shown = computed(() => props.steps.slice(0, at.value + 1))
</script>

<template>
  <div class="min-w-0 text-base" role="status" :aria-busy="busy">
    <Button variant="ghost" class="group -mx-1 !gap-3 !bg-transparent !px-1" :aria-expanded="open" @click="open = !open">
      <template #prefix><Sparkle :live="busy" class="size-4 transition-colors duration-300" :class="halted ? 'text-ink-gray-4' : 'text-ink-gray-7'" /></template>
      <span v-if="busy"><span class="ui-sweep text-base-medium">Thinking</span><span class="ms-2 tabular-nums text-ink-gray-5">{{ spent }}s</span></span>
      <span v-else class="ui-in text-base-medium text-ink-gray-8">{{ halted ? 'Stopped after' : 'Worked for' }} {{ worked }}s</span>
      <template #suffix><span class="lucide-chevron-down size-4 text-ink-gray-5 transition" :class="[!open && '-rotate-90', !(folds && !busy) && 'opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100']" aria-hidden="true" /></template>
    </Button>
    <div class="grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none" :class="open ? 'grid-rows-[1fr]' : 'grid-rows-[0fr] opacity-0'" :inert="!open">
      <ol class="min-h-0 overflow-hidden">
        <li v-for="(s, i) in shown" :key="i" class="relative flex gap-3 pt-3" :class="live && 'ui-in'">
          <span v-if="i < shown.length - 1 || done" class="absolute start-[7.5px] bottom-[-0.6rem] w-px bg-[var(--outline-gray-1)]" :class="s.icon ? 'top-8' : 'top-7'" aria-hidden="true" />
          <span class="grid size-4 shrink-0 place-items-center" aria-hidden="true">
            <span v-if="s.icon" :class="s.icon" class="size-4 text-ink-gray-6" />
            <span v-else class="transition-all duration-300" :class="i < at || halted ? 'size-1.5 rounded-full bg-surface-gray-5' : 'ui-pulse size-2 rounded-full bg-surface-gray-7'" />
          </span>
          <div class="min-w-0 flex-1">
            <p class="leading-4" :class="i < at || halted ? 'text-ink-gray-7' : 'ui-sweep'">{{ i < at ? (s.done ?? s.label) : s.label }}</p>
            <ul v-if="s.sources?.length" class="mt-2.5 flex flex-wrap gap-2">
              <li v-for="(c, n) in s.sources.slice(0, 4)" :key="c.title" class="flex max-w-full" :class="live && 'ui-pop'" :style="{ animationDelay: `${n * 160}ms` }">
                <Badge size="lg" class="max-w-full">
                  <template #prefix><Mark v-if="c.company" :company="c.company" size="sm" class="!size-3.5" /><span v-else :class="c.icon ?? 'lucide-file-text'" class="size-3 shrink-0" aria-hidden="true" /></template>
                  <span class="min-w-0 truncate">{{ c.title }}</span>
                </Badge>
              </li>
              <li v-if="s.sources.length > 4" class="flex h-6 items-center px-1.5 text-sm text-ink-gray-5" :class="live && 'ui-pop'" style="animation-delay: 640ms">+{{ s.sources.length - 4 }} more</li>
            </ul>
          </div>
        </li>
        <li v-if="done" class="flex items-center gap-3 pt-3" :class="live && 'ui-in'"><span class="grid size-4 shrink-0 place-items-center rounded-full bg-surface-gray-7" aria-hidden="true"><span class="lucide-check size-3 text-ink-base" /></span><span class="leading-4 text-ink-gray-7">Finished</span></li>
      </ol>
    </div>
  </div>
</template>
