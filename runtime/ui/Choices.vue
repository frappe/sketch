<script setup lang="ts">
// Pick one from a few options that need more than a word each: a plan, a room, a time, a delivery method.
import Mark from './Mark.vue'
import { useSurface } from './surfaces'
import type { Tone } from './tones'
defineProps<{ options: { value: string; title: string; text?: string; end?: string; icon?: string; tone?: Tone; person?: string; company?: string; disabled?: boolean }[]; columns?: 1 | 2 | 3 }>()
const value = defineModel<string>()
const { drawn, card, hover } = useSurface()
const COLS = { 1: '', 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3' }
</script>

<template>
  <div role="radiogroup" class="grid gap-2" :class="COLS[columns ?? 1]">
    <button
      v-for="o in options" :key="o.value" :data-ground="value === o.value ? 'base' : drawn" type="button" role="radio" :aria-checked="value === o.value" :disabled="o.disabled"
      class="flex min-w-0 gap-3 rounded-6 p-3 text-start transition-colors disabled:opacity-50"
      :class="[o.text ? 'items-start' : 'items-center', value === o.value ? 'bg-surface-base ring-[1.5px] ring-[var(--outline-gray-8)]' : [card, !o.disabled && hover]]" @click="value = o.value"
    >
      <Mark v-if="o.icon || o.person || o.company" :icon="o.icon" :tone="o.tone" :person="o.person" :company="o.company" size="lg" />
      <span class="min-w-0 flex-1"><span class="block truncate text-base-medium text-ink-gray-9">{{ o.title }}</span><span v-if="o.text" class="mt-1 block text-p-sm text-ink-gray-6">{{ o.text }}</span></span>
      <span v-if="o.end" class="shrink-0 text-base-medium tabular-nums text-ink-gray-7">{{ o.end }}</span>
    </button>
  </div>
</template>
