<script setup lang="ts">
// What happened, newest first: faces for people, soft icons for the system, one line joining them.
import Mark from './Mark.vue'
import type { Tone } from './tones'
defineProps<{ items: { title: string; person?: string; icon?: string; tone?: Tone; time: string; text?: string }[] }>()
</script>

<template>
  <ol>
    <li v-for="(e, i) in items" :key="i" class="relative flex gap-3 pb-5 last:pb-0">
      <span v-if="i < items.length - 1" class="absolute start-3 top-8 bottom-1 w-px bg-[var(--outline-gray-2)]" aria-hidden="true" />
      <Mark :person="e.person" :icon="e.icon" :tone="e.tone" :class="!e.person && '!rounded-full'" />
      <div class="min-w-0 flex-1 pt-1">
        <div class="flex items-baseline gap-3"><p class="min-w-0 text-base text-ink-gray-8"><span v-if="e.person" class="text-base-medium text-ink-gray-9">{{ e.person }}</span> {{ e.title }}</p><time class="ms-auto shrink-0 text-sm tabular-nums text-ink-gray-5">{{ e.time }}</time></div>
        <p v-if="e.text" class="mt-2 rounded-5 bg-surface-gray-1 px-3 py-2.5 text-p-base text-ink-gray-8">{{ e.text }}</p>
      </div>
    </li>
  </ol>
</template>
