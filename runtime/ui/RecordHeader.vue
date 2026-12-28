<script setup lang="ts">
// The top of a record: a large mark, the name once, who or where, and its actions on the same line.
import { inject } from 'vue'
import Mark from './Mark.vue'
import { IN_COLUMN, RECORD } from './surfaces'
import type { Tone } from './tones'
defineProps<{ title: string; sub?: string; person?: string; company?: string; icon?: string; image?: string; tone?: Tone; facts?: { icon: string; label: string }[] }>()
// In a side column it heads what was picked there, and the page is still about the rest.
if (!inject(IN_COLUMN, false)) inject<(() => void) | undefined>(RECORD, undefined)?.()
</script>

<template>
  <div data-record-header class="flex flex-wrap items-start gap-4">
    <Mark :person="person" :company="company" :icon="icon" :image="image" :tone="tone" size="2xl" />
    <div class="min-w-0 flex-1 self-center">
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1.5"><h1 class="text-2xl-semibold text-ink-gray-9">{{ title }}</h1><slot name="status" /></div>
      <p v-if="sub" class="mt-1.5 text-base text-ink-gray-6">{{ sub }}</p>
    </div>
    <div v-if="$slots.actions" class="flex items-center gap-2 self-center"><slot name="actions" /></div>
    <div v-if="facts?.length" class="flex w-full flex-wrap gap-x-5 gap-y-2 text-base text-ink-gray-7">
      <span v-for="f in facts" :key="f.label" class="flex items-center gap-2"><span :class="f.icon" class="size-4 text-ink-gray-5" aria-hidden="true" />{{ f.label }}</span>
    </div>
  </div>
</template>
