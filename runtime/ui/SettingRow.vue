<script setup lang="ts">
// One setting: what it is on the left, its control on the right. Rows sit in a <Panel flush>.
import Mark from './Mark.vue'
import type { Tone } from './tones'
defineProps<{ title: string; text?: string; icon?: string; tone?: Tone; person?: string; company?: string }>()
</script>

<template>
  <div class="mx-3 flex min-h-16 items-center gap-3 py-3 [&+&]:border-t [&+&]:border-outline-gray-1">
    <Mark v-if="icon || person || company" :icon="icon" :tone="tone" :person="person" :company="company" size="lg" />
    <div class="min-w-0 flex-1">
      <div class="text-base-medium text-ink-gray-9">{{ title }}</div>
      <p v-if="text" class="mt-1 text-p-sm text-ink-gray-6">{{ text }}</p>
    </div>
    <div class="flex shrink-0 items-center gap-2"><slot /></div>
  </div>
</template>
