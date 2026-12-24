<script setup lang="ts">
// An assistant at work: what it is doing, step by step, with the sources it opens. `live` plays it; without it the steps
// are done. The head folds the steps away.
import { computed, onMounted, ref, watch } from 'vue'
import { useIntervalFn } from '@vueuse/core'
import Mark from './Mark.vue'
import { useTimers, type Step } from './chat'
import { addStyles } from './styles'
const props = defineProps<{ steps: Step[]; live?: boolean; seconds?: number; /** Folds itself when it is done, as in a chat. */ folds?: boolean; /** The person pressed Stop. */ halted?: boolean }>()
const emit = defineEmits<{ done: [] }>()
addStyles()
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
const shown = computed(() => props.steps.slice(0, at.value + 1))
</script>

<template>
  <div class="min-w-0 text-base" role="status" :aria-busy="busy">
    <button type="button" class="group -mx-1 flex h-7 items-center gap-3 rounded-4 px-1 text-start" :aria-expanded="open" @click="open = !open">
      <span class="grid size-4 shrink-0 grid-cols-3 place-content-center gap-[1.5px]" aria-hidden="true"><span v-for="i in 9" :key="i" class="size-[3.5px] rounded-[1px] bg-surface-blue-6" :class="[busy && 'ui-cell', halted && 'opacity-40']" :style="{ animationDelay: `${(((i - 1) % 3) + Math.floor((i - 1) / 3)) * 130}ms` }" /></span>
      <span v-if="busy"><span class="ui-sweep text-base-medium">Thinking</span><span class="ms-2 tabular-nums text-ink-gray-5">{{ spent }}s</span></span>
      <span v-else class="ui-in text-base-medium text-ink-gray-8">{{ halted ? 'Stopped after' : 'Worked for' }} {{ worked }}s</span>
      <span class="lucide-chevron-down size-4 text-ink-gray-5 transition" :class="[!open && '-rotate-90', !(folds && !busy) && 'opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100']" aria-hidden="true" />
    </button>
    <div class="grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none" :class="open ? 'grid-rows-[1fr]' : 'grid-rows-[0fr] opacity-0'" :inert="!open">
      <ol class="min-h-0 overflow-hidden">
        <li v-for="(s, i) in shown" :key="i" class="relative flex gap-3 pt-3" :class="live && 'ui-in'">
          <span v-if="i < shown.length - 1 || done" class="absolute start-[7.5px] bottom-[-0.6rem] w-px bg-[var(--outline-gray-2)]" :class="s.icon ? 'top-8' : 'top-7'" aria-hidden="true" />
          <span class="grid size-4 shrink-0 place-items-center" aria-hidden="true">
            <span v-if="s.icon" :class="s.icon" class="size-4 text-ink-gray-6" />
            <span v-else class="transition-all duration-300" :class="i < at || halted ? 'size-1.5 rounded-full bg-surface-gray-5' : 'ui-pulse size-2 rounded-[2px] bg-surface-blue-6'" />
          </span>
          <div class="min-w-0 flex-1">
            <p class="leading-4" :class="i < at || halted ? 'text-ink-gray-7' : 'ui-sweep'">{{ i < at ? (s.done ?? s.label) : s.label }}</p>
            <ul v-if="s.sources?.length" class="mt-2.5 flex flex-wrap gap-2">
              <li v-for="(c, n) in s.sources.slice(0, 4)" :key="c.title" class="flex h-7 max-w-full items-center gap-2 rounded-4 bg-surface-gray-2 ps-1.5 pe-2.5 text-ink-gray-8" :class="live && 'ui-pop'" :style="{ animationDelay: `${n * 160}ms` }">
                <Mark v-if="c.company" :company="c.company" size="sm" class="!size-4" /><span v-else :class="c.icon ?? 'lucide-file-text'" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" /><span class="truncate text-sm">{{ c.title }}</span>
              </li>
              <li v-if="s.sources.length > 4" class="flex h-7 items-center px-1.5 text-sm text-ink-gray-5" :class="live && 'ui-pop'" style="animation-delay: 640ms">+{{ s.sources.length - 4 }} more</li>
            </ul>
          </div>
        </li>
        <li v-if="done" class="flex items-center gap-3 pt-3" :class="live && 'ui-in'"><span class="grid size-4 shrink-0 place-items-center rounded-full bg-surface-blue-6" aria-hidden="true"><span class="lucide-check size-3 text-white" /></span><span class="leading-4 text-ink-gray-7">Finished</span></li>
      </ol>
    </div>
  </div>
</template>
