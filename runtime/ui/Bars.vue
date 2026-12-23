<script setup lang="ts">
// A ranked breakdown: each row's fill is its share. Reads better than a bar chart for named things.
import { computed } from 'vue'
import Mark from './Mark.vue'
const props = defineProps<{ items: { label: string; value: number; display?: string; person?: string; company?: string; icon?: string }[] }>()
const top = computed(() => Math.max(1, ...props.items.map((i) => i.value)))
</script>

<template>
  <ul class="space-y-1">
    <li v-for="i in items" :key="i.label" class="relative flex h-9 items-center gap-2.5 px-2.5">
      <span class="absolute inset-y-0 start-0 rounded-4 bg-[color-mix(in_srgb,var(--chart-sequential-3)_16%,transparent)]" :style="{ width: `max(${(i.value / top) * 100}%, 0.5rem)` }" aria-hidden="true" />
      <Mark v-if="i.person || i.company || i.icon" class="relative" :person="i.person" :company="i.company" :icon="i.icon" size="sm" />
      <span class="relative truncate text-base text-ink-gray-8">{{ i.label }}</span>
      <span class="relative ms-auto text-base tabular-nums text-ink-gray-7">{{ i.display ?? i.value }}</span>
    </li>
  </ul>
</template>
