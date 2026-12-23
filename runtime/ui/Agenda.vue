<script setup lang="ts">
// What is on today, in order: a coloured edge, the time over the title, and who is there. Goes in a Panel.
import { RouterLink } from 'vue-router'
import People from './People.vue'
import { DOT, type Tone } from './tones'
defineProps<{ items: { time: string; title: string; sub?: string; tone?: Tone; people?: string[]; to?: string; past?: boolean }[] }>()
const emit = defineEmits<{ open: [item: any] }>()
const TURN: Tone[] = ['amber', 'blue', 'pink', 'teal', 'violet']
</script>

<template>
  <ul class="-mx-2 space-y-1">
    <li v-for="(i, n) in items" :key="n">
      <component :is="i.to ? RouterLink : 'button'" v-bind="i.to ? { to: i.to } : { type: 'button' }" class="flex w-full items-center gap-3 rounded-4 p-2 text-start transition-colors hover:bg-surface-gray-1" :class="i.past && 'opacity-60'" @click="emit('open', i)">
        <span :class="DOT[i.tone ?? TURN[n % TURN.length]]" class="h-9 w-[3px] shrink-0 rounded-full" aria-hidden="true" />
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm tabular-nums text-ink-gray-5">{{ i.time }}{{ i.sub ? ` · ${i.sub}` : '' }}</span>
          <span class="mt-1.5 block truncate text-base-medium text-ink-gray-8">{{ i.title }}</span>
        </span>
        <People v-if="i.people?.length" :names="i.people" size="sm" />
      </component>
    </li>
  </ul>
</template>
