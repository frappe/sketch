<script setup lang="ts">
// The mark in front of a state: a dot, a ring for a stage, or an icon. It fits the 12px a Badge gives its prefix.
import { DOT, INK, type Tone } from './tones'
defineProps<{ tone: Tone; icon?: string; ring?: boolean }>()
</script>

<template>
  <span v-if="icon" :class="icon" class="size-3 shrink-0" aria-hidden="true" />
  <span v-else-if="ring" class="size-2.5 shrink-0 rounded-full border-[2.5px]" :style="{ borderColor: INK[tone] }" aria-hidden="true" />
  <span v-else :class="DOT[tone]" class="size-2 shrink-0 rounded-full" aria-hidden="true" />
</template>
