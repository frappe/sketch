<script setup lang="ts">
// A ranked breakdown: each row's fill is its share. Reads better than a bar chart for named things.
import { computed } from 'vue'
import Mark from './Mark.vue'
const props = defineProps<{ items: { label: string; value: number; display?: string; person?: string; company?: string; icon?: string }[] }>()
const top = computed(() => Math.max(1, ...props.items.map((i) => i.value)))
// Every figure takes the width of the longest, so the bars all end on one line.
const widest = computed(() => Math.max(...props.items.map((i) => String(i.display ?? i.value).length)))
</script>

<template>
  <ul class="space-y-1">
    <li v-for="i in items" :key="i.label" class="flex items-center gap-3">
      <span class="relative flex h-9 min-w-0 flex-1 items-center gap-2.5 px-2.5">
        <span class="absolute inset-y-0 start-0 rounded-4 bg-[color-mix(in_srgb,var(--chart-sequential-3)_16%,transparent)]" :style="{ width: `max(${(i.value / top) * 100}%, 0.5rem)` }" aria-hidden="true" />
        <Mark v-if="i.person || i.company || i.icon" class="relative" :person="i.person" :company="i.company" :icon="i.icon" size="sm" />
        <span class="relative truncate text-base text-ink-gray-8">{{ i.label }}</span>
      </span>
      <span class="shrink-0 text-end text-base tabular-nums text-ink-gray-7" :style="{ minWidth: `${widest}ch` }">{{ i.display ?? i.value }}</span>
    </li>
  </ul>
</template>
