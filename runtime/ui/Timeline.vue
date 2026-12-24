<script setup lang="ts">
// What happened, newest first: faces for people, soft icons for the system, one line joining them.
import { Badge } from 'frappe-ui'
import Mark from './Mark.vue'
import { useSurface } from './surfaces'
import type { Tone } from './tones'
defineProps<{ items: { title: string; person?: string; icon?: string; tone?: Tone; time: string; text?: string; subject?: string; facts?: { icon: string; label: string }[]; files?: { name: string; note?: string }[] }[] }>()
const { drawn, card } = useSurface()
</script>

<template>
  <ol>
    <li v-for="(e, i) in items" :key="i" class="relative flex gap-3 pb-5 last:pb-0">
      <span v-if="i < items.length - 1" class="absolute start-3 top-8 bottom-1 w-px bg-[var(--outline-gray-2)]" aria-hidden="true" />
      <Mark :person="e.person" :icon="e.icon" :tone="e.tone" :class="!e.person && '!rounded-full'" />
      <div class="min-w-0 flex-1 pt-1">
        <div class="flex items-baseline gap-3"><p class="min-w-0 text-base text-ink-gray-8"><span v-if="e.person" class="text-base-medium text-ink-gray-9">{{ e.person }}</span> {{ e.title }}</p><time class="ms-auto shrink-0 text-sm tabular-nums text-ink-gray-5">{{ e.time }}</time></div>
        <!-- A note sits on gray. An email or a call, which has a subject, facts or files, is a card. -->
        <p v-if="e.text && !e.subject && !e.files && !e.facts" class="mt-2 rounded-5 bg-surface-gray-1 px-3 py-2.5 text-p-base text-ink-gray-8">{{ e.text }}</p>
        <div v-else-if="e.subject || e.files || e.facts" :data-ground="drawn" class="mt-2 space-y-2.5 rounded-5 px-3.5 py-3" :class="card">
          <p v-if="e.subject" class="text-base-medium text-ink-gray-9">{{ e.subject }}</p>
          <p v-if="e.text" class="whitespace-pre-line text-p-base text-ink-gray-7">{{ e.text }}</p>
          <div v-if="e.facts" class="flex flex-wrap gap-1.5"><Badge v-for="f in e.facts" :key="f.label" size="lg" :label="f.label" class="!gap-1.5 !text-sm !tracking-normal !text-ink-gray-7 [&>*:first-child]:!size-auto"><template #prefix><span :class="f.icon" class="size-3.5" aria-hidden="true" /></template></Badge></div>
          <div v-if="e.files" class="flex flex-wrap gap-2"><span v-for="f in e.files" :key="f.name" class="flex min-w-40 items-center gap-2.5 rounded-4 px-2.5 py-2" :class="drawn === 'gray' ? 'bg-surface-base' : 'bg-surface-gray-1'"><span class="lucide-file-text size-4 text-ink-gray-6" aria-hidden="true" /><span class="min-w-0"><span class="block truncate text-sm-medium text-ink-gray-8">{{ f.name }}</span><span v-if="f.note" class="mt-0.5 block text-xs text-ink-gray-5">{{ f.note }}</span></span></span></div>
        </div>
      </div>
    </li>
  </ol>
</template>
