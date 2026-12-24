<script setup lang="ts">
// A dot and a word. The tone is guessed from the word unless you pass one. `ring` marks a stage rather than a state.
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import { DOT, INK, stageTone, toneOf, type Tone } from './tones'
const props = defineProps<{ label: string; tone?: Tone; icon?: string; ring?: boolean }>()
const tint = computed(() => props.tone ?? (props.ring ? stageTone : toneOf)(props.label))
</script>

<template>
  <!-- `[&]:` beats Badge's own size and still gives way to a class passed in. -->
  <Badge data-status variant="ghost" size="lg" :label="label" class="min-w-0 !h-auto !gap-2 !overflow-visible !px-0 !tracking-normal !text-ink-gray-8 [&]:text-base [&>*:first-child]:!size-auto">
    <template #prefix>
      <span v-if="icon" :class="icon" class="size-4 text-ink-gray-6" aria-hidden="true" />
      <span v-else-if="ring" class="size-3 rounded-full border-[3px]" :style="{ borderColor: INK[tint] }" aria-hidden="true" />
      <span v-else :class="DOT[tint]" class="size-2 rounded-full" aria-hidden="true" />
    </template>
  </Badge>
</template>
