<script setup lang="ts">
// A gray block inside a card: what happens next, what holds it up, a quote, a short summary. It has no border, and turns
// white when it stands on gray.
import Mark from './Mark.vue'
import { useSurface } from './surfaces'
import { INK, type Tone } from './tones'
defineProps<{ title?: string; text?: string; label?: string; icon?: string; tone?: Tone; person?: string; company?: string }>()
const { drawn, card } = useSurface(() => 'gray')
</script>

<template>
  <div :data-ground="drawn" data-inset class="min-w-0 rounded-5 px-3 py-2.5" :class="card">
    <div v-if="title || text || label" class="flex gap-2.5" :class="[label, title, text].filter(Boolean).length > 1 ? 'items-start' : 'items-center'">
      <Mark v-if="person || company" :person="person" :company="company" size="sm" />
      <span v-else-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" :style="tone && tone !== 'gray' && { color: INK[tone] }" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <p v-if="label" class="mb-1.5 truncate text-sm text-ink-gray-5">{{ label }}</p>
        <p v-if="title" class="text-base-medium text-ink-gray-8">{{ title }}</p>
        <p v-if="text" class="text-p-sm text-ink-gray-6" :class="title && 'mt-1'">{{ text }}</p>
      </div>
      <div v-if="$slots.end" class="flex shrink-0 items-center gap-2 self-center text-sm text-ink-gray-6"><slot name="end" /></div>
    </div>
    <slot />
  </div>
</template>
