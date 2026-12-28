<script setup lang="ts">
// A ranked breakdown: each row's fill is its share. Reads better than a bar chart for named things.
import { computed } from 'vue'
import { Progress } from 'frappe-ui'
import Mark from './Mark.vue'
const props = defineProps<{ items: { label: string; value: number; display?: string; person?: string; company?: string; icon?: string }[] }>()
// A share is of a whole, so amounts above and below zero are listed with no fill.
const signed = computed(() => props.items.some((i) => i.value < 0))
const top = computed(() => Math.max(1, ...props.items.map((i) => i.value)))
// Every figure takes the width of the longest, so the bars all end on one line.
const widest = computed(() => Math.max(...props.items.map((i) => String(i.display ?? i.value).length)))
// Bars of one length rank nothing (`check` reads this).
const off = computed(() => (props.items.length > 2 && new Set(props.items.map((i) => i.value)).size === 1 ? `all ${props.items.length} bars ("${props.items[0].label}" and the rest) are the same length: give them the figures they would really have` : undefined))
</script>

<template>
  <ul class="space-y-1" :data-off="off">
    <li v-for="i in items" :key="i.label" class="flex items-center gap-3">
      <span class="relative flex h-9 min-w-0 flex-1 items-center gap-2.5" :class="!signed && 'px-2.5'">
        <Progress v-if="!signed" :value="Math.max(2, (i.value / top) * 100)" class="!absolute inset-0 [&_[role=progressbar]]:!h-full [&_[role=progressbar]]:!rounded-4 [&_[role=progressbar]]:!bg-transparent [&_[role=progressbar]>*]:!rounded-4 [&_[role=progressbar]>*]:!bg-[color-mix(in_srgb,var(--chart-sequential-2)_18%,transparent)]" aria-hidden="true" />
        <Mark v-if="i.person || i.company || i.icon" class="relative" :person="i.person" :company="i.company" :icon="i.icon" size="sm" />
        <span class="relative truncate text-base text-ink-gray-8">{{ i.label }}</span>
      </span>
      <span class="shrink-0 text-end text-base tabular-nums text-ink-gray-7" :style="{ minWidth: `${widest}ch` }">{{ i.display ?? i.value }}</span>
    </li>
  </ul>
</template>
