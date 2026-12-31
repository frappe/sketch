<script setup lang="ts">
/**
 * "Better on a laptop": one quiet line, on a phone alone, where the job of a screen is truly worse there. It says so where
 * it matters, never stands in the way, and once closed it stays closed in this browser.
 *
 * `place` is what is remembered: places that say the same thing share one, so nobody closes the same line twice.
 * `floating` is over a page (the Viewer), where it needs a surface of its own.
 */
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'

const props = defineProps<{ place: 'agent' | 'design' | 'tweak'; text: string; floating?: boolean }>()

const key = `sketch:laptop-note:${props.place}`

function wasClosed(): boolean {
  try {
    return localStorage.getItem(key) === 'closed'
  } catch {
    return false
  }
}
const closed = ref(wasClosed())

function close(): void {
  closed.value = true
  try {
    localStorage.setItem(key, 'closed')
  } catch {
    // No storage: closed for this visit.
  }
}
</script>

<template>
  <Transition
    enter-from-class="opacity-0"
    enter-active-class="transition-opacity duration-200 ease-out"
    leave-active-class="transition-opacity duration-150 ease-in"
    leave-to-class="opacity-0"
  >
    <div
      v-if="phone && !closed"
      class="flex items-center gap-2.5 rounded-6 py-1.5 pl-3 pr-1.5 text-left"
      :class="floating ? 'border border-outline-gray-1 bg-surface-elevation-2 shadow-lg' : 'bg-surface-gray-2'"
      data-laptop-note
      role="note"
    >
      <span aria-hidden="true" class="lucide-laptop size-4 shrink-0 text-ink-gray-5" />
      <p class="min-w-0 flex-1 text-pretty text-p-sm text-ink-gray-7">{{ text }}</p>
      <Button data-tap="wide" icon="lucide-x" label="Close" size="md" theme="gray" variant="ghost" @click="close" />
    </div>
  </Transition>
</template>
