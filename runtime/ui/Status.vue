<script setup lang="ts">
// A dot and a word. The tone is guessed from the word unless you pass one. `ring` marks a stage rather than a state.
import { computed } from 'vue'
import { DOT, INK, stageTone, toneOf, type Tone } from './tones'
const props = defineProps<{ label: string; tone?: Tone; icon?: string; ring?: boolean }>()
const tint = computed(() => props.tone ?? (props.ring ? stageTone : toneOf)(props.label))
</script>

<template>
  <span data-status class="inline-flex min-w-0 items-center gap-2 text-base text-ink-gray-8">
    <span v-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
    <span v-else-if="ring" class="size-3 shrink-0 rounded-full border-[3px]" :style="{ borderColor: INK[tint] }" aria-hidden="true" />
    <span v-else :class="DOT[tint]" class="size-2 shrink-0 rounded-full" aria-hidden="true" />
    <span class="truncate">{{ label }}</span>
  </span>
</template>
