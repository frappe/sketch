<script setup lang="ts">
// Pick on the left, work on the right: an inbox, approvals, tickets, chat. Use inside <Page fill>. On a phone only
// one side shows, and `open` says which.
import { Button, ScrollArea } from 'frappe-ui'
import { List } from 'frappe-ui/list'
defineProps<{ width?: string }>()
const open = defineModel<boolean>('open', { default: false })
</script>

<template>
  <div class="-mx-3 -mt-4 flex min-h-0 flex-1 sm:-mx-5">
    <div class="flex min-h-0 shrink-0 flex-col w-full border-outline-gray-1 lg:w-[var(--split-list)] lg:border-e" :class="open && 'max-lg:hidden'" :style="{ '--split-list': width ?? '22rem' }">
      <div v-if="$slots.top" class="flex shrink-0 items-center gap-2 px-3 pt-3 pb-2"><slot name="top" /></div>
      <ScrollArea class="min-h-0 flex-1" viewport-class="px-2 pt-1 pb-6"><List divider="none"><slot name="list" /></List></ScrollArea>
    </div>
    <div class="flex min-h-0 min-w-0 flex-1 flex-col" :class="!open && 'max-lg:hidden'">
      <div class="px-2 pt-2 lg:hidden"><Button variant="ghost" icon-left="lucide-chevron-left" label="Back" @click="open = false" /></div>
      <ScrollArea class="min-h-0 flex-1" viewport-class="px-4 pt-6 pb-10 sm:px-8"><div class="mx-auto w-full max-w-[46rem]"><slot /></div></ScrollArea>
      <div v-if="$slots.footer" class="shrink-0 border-t border-outline-gray-1 px-4 py-3 sm:px-8"><div class="mx-auto w-full max-w-[46rem]"><slot name="footer" /></div></div>
    </div>
  </div>
</template>
