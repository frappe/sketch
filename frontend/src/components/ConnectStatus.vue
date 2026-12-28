<script setup lang="ts">
/**
 * The one status line of first use, and what hangs under it.
 *
 * - Waiting: the prompt was copied and no agent has reached /mcp yet.
 * - Building: the agent has made the first prototype and is still writing it. The count is the files in the tree, the
 *   list is the newest three written since the last commit, so it keeps its size while the count climbs. The prototype
 *   shows as a row: Open (once it has a file) and Start over.
 * - Paused: no file write or agent tool call for 5 minutes and still uncommitted. The line reads "Paused · title", and
 *   the row keeps Building's layout with Open, a copy of the prompt that continues it, and Start over. It goes back to
 *   Building on the agent's next file write or tool call.
 * - Arrival: the first prototype is committed. A small card with Open, until the person opens it.
 *
 * The real app does not know which agent app wrote the prototype, so the arrival card says "your agent".
 */
import { computed, onBeforeUnmount, ref } from 'vue'
import { Button } from 'frappe-ui'
import PrototypePreview from './PrototypePreview.vue'
import { usePrototypeDelete } from '../usePrototypeDelete'
import { copyText } from '../store'
import type { ConnectStep, Prototype } from '../types'

const props = defineProps<{ step: ConnectStep; prototype?: Prototype | null }>()
const emit = defineEmits<{ open: []; view: []; removed: [] }>()
const { remove, askStartOver } = usePrototypeDelete(() => emit('removed'))

const files = computed(() => props.prototype?.file_count ?? 0)
const written = computed(() => props.prototype?.writing ?? [])

const line = computed(() => {
  switch (props.step) {
    case 'Waiting':
      return { dot: 'animate-pulse bg-surface-amber-7', text: 'Waiting for your agent…', strong: false }
    case 'Building':
      return { dot: 'animate-pulse bg-surface-amber-7', text: 'Building your first prototype…', strong: false }
    case 'Paused':
      return { dot: 'bg-surface-gray-5', text: `Paused · ${props.prototype?.title ?? ''}`, strong: false }
    default:
      return { dot: 'bg-surface-green-7', text: 'Your first prototype is ready', strong: true }
  }
})

const copied = ref(false)
let timer: number | undefined

/** What the agent is told: continue when it has files, build when there is nothing yet (the button says "start again"). */
async function copyContinue(): Promise<void> {
  if (!props.prototype) return
  // `copyText` shows its own error toast and rethrows, so a refused copy changes nothing here.
  try {
    await copyText(
      files.value
        ? `Continue building my Sketch prototype '${props.prototype.title}'`
        : `Build my Sketch prototype '${props.prototype.title}'`,
    )
  } catch {
    return
  }
  copied.value = true
  window.clearTimeout(timer)
  timer = window.setTimeout(() => (copied.value = false), 2000)
}

onBeforeUnmount(() => window.clearTimeout(timer))
</script>

<template>
  <div>
    <div class="flex items-start gap-2 py-1">
      <span aria-hidden="true" class="mt-1.5 size-2 shrink-0 rounded-full" :class="line.dot" />
      <p
        aria-live="polite"
        class="min-w-0 flex-1 text-p-sm"
        :class="[line.strong ? 'text-ink-gray-8' : 'text-ink-gray-6', step === 'Paused' ? 'truncate' : 'text-pretty']"
        :title="step === 'Paused' ? line.text : undefined"
      >
        {{ line.text }}
      </p>
      <span v-if="step === 'Paused' || (step === 'Building' && files)" class="shrink-0 text-xs tabular-nums text-ink-gray-5">
        {{ files }} {{ files === 1 ? 'file' : 'files' }}
      </span>
    </div>

    <!-- The title takes the row and truncates; on a phone it gets a line of its own and the buttons wrap under it. -->
    <div
      v-if="(step === 'Building' || step === 'Paused') && prototype"
      class="mt-3 flex flex-wrap items-center gap-x-1 gap-y-2 rounded-6 border border-outline-gray-1 py-2 pl-3 pr-2"
    >
      <p
        class="min-w-0 basis-full truncate text-base-medium text-ink-gray-8 sm:flex-1 sm:basis-0"
        :title="prototype.title"
      >
        {{ prototype.title }}
      </p>
      <Button v-if="files" class="shrink-0" label="Open" theme="gray" variant="subtle" @click="emit('view')" />
      <!-- Both labels sit in one grid cell, so "Copied" never changes the button's width. -->
      <Button v-if="step === 'Paused'" class="shrink-0" theme="gray" variant="solid" @click="copyContinue">
        <span class="grid">
          <span class="col-start-1 row-start-1" :class="copied ? 'invisible' : ''">
            {{ files ? 'Copy prompt to continue' : 'Copy prompt to start again' }}
          </span>
          <span
            class="col-start-1 row-start-1 flex items-center justify-center gap-1.5"
            :class="copied ? '' : 'invisible'"
          >
            <span aria-hidden="true" class="lucide-check size-4" />
            Copied
          </span>
        </span>
      </Button>
      <span aria-live="polite" class="sr-only">{{ copied ? 'Prompt copied' : '' }}</span>
      <Button
        class="shrink-0 !text-ink-gray-5 hover:!text-ink-gray-7"
        :disabled="remove.loading"
        label="Start over"
        theme="gray"
        variant="ghost"
        @click="askStartOver(prototype)"
      />
    </div>

    <ul
      v-if="step === 'Building' && written.length"
      class="mt-2 space-y-1 rounded-4 bg-surface-gray-1 p-3 font-mono text-xs text-ink-gray-7"
    >
      <li v-for="name in written" :key="name" class="tick-in flex items-center gap-2">
        <span aria-hidden="true" class="lucide-check size-3.5 shrink-0 text-ink-gray-5" />
        <span class="min-w-0 truncate">{{ name }}</span>
      </li>
    </ul>

    <div v-if="step === 'Arrival' && prototype" class="mt-3 rounded-6 border border-outline-gray-1 p-3">
      <div class="flex items-center gap-3">
        <!-- The picture is decoration here: Open is the one way in, so opening it also ends the arrival. -->
        <div aria-hidden="true" class="pointer-events-none w-40 shrink-0">
          <PrototypePreview :href="prototype.viewer_path" :thumbnail="prototype.thumbnail" />
        </div>
        <div class="min-w-0">
          <p class="truncate text-base-medium text-ink-gray-8">{{ prototype.title }}</p>
          <p class="mt-0.5 text-xs text-ink-gray-5">Made {{ prototype.updated }}</p>
          <Button class="mt-3" label="Open" theme="gray" variant="solid" @click="emit('open')" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tick-in {
  animation: tick-in 160ms ease-out;
}

@keyframes tick-in {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .tick-in {
    animation: none;
  }
}
</style>
