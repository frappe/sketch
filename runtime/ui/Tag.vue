<script setup lang="ts">
// A quiet outlined chip for a category. Give it a tone for a coloured dot, or an icon.
import { DOT, type Tone } from './tones'
defineProps<{ label: string; tone?: Tone; icon?: string }>()
</script>

<template>
  <span class="inline-flex h-6 max-w-full items-center gap-1.5 rounded-full border border-outline-gray-2 px-2 text-sm text-ink-gray-7">
    <span v-if="icon" :class="icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
    <span v-else-if="tone" :class="DOT[tone]" class="size-2 shrink-0 rounded-full" aria-hidden="true" />
    <span class="truncate">{{ label }}</span>
  </span>
</template>
