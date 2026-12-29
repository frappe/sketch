<script setup lang="ts">
import { computed } from 'vue'
import Heading from './Heading.vue'
import Rich from './Rich.vue'

// Two to four things to weigh or act on. `numbered` when the order matters.
const props = defineProps<{ cards: { title: string; text?: string; points?: string[] }[]; numbered?: boolean }>()
const columns = computed(() => ({ 1: '', 3: 'sm:grid-cols-3' })[props.cards.length] ?? 'sm:grid-cols-2')
</script>

<template>
  <ol class="grid grid-cols-1 gap-3" :class="columns">
    <li v-for="(card, i) in cards" :key="i" class="min-w-0 rounded-5 border border-outline-gray-2 p-4">
      <p v-if="numbered" class="mb-1.5 text-sm tabular-nums text-ink-gray-5">{{ i + 1 }}</p>
      <Heading :level="3"><Rich :text="card.title" /></Heading>
      <p v-if="card.text" class="mt-1.5 text-p-base text-ink-gray-7"><Rich :text="card.text" /></p>
      <ul v-if="card.points?.length" class="mt-1.5 list-disc space-y-1 pl-4 marker:text-ink-gray-4">
        <li v-for="(point, p) in card.points" :key="p" class="text-p-base text-ink-gray-7"><Rich :text="point" /></li>
      </ul>
    </li>
  </ol>
</template>
