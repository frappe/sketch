<script setup lang="ts">
import { computed } from 'vue'
import Rich from './Rich.vue'

// Amounts against each other. `mark` turns one bar red. `total` draws each bar as a share of it.
const props = defineProps<{ bars: { label: string; value: number; text?: string; note?: string; mark?: boolean }[]; total?: number }>()
const most = computed(() => props.total || Math.max(...props.bars.map((b) => b.value)))
// Nothing is no bar, or an empty share. Anything more is one a person can see.
const width = (value: number) => (value > 0 ? `max(3px, ${Math.min(100, (value / most.value) * 100)}%)` : '0')
</script>

<template>
  <ul class="space-y-4 rounded-5 bg-surface-gray-1 p-5">
    <li v-for="(bar, i) in bars" :key="i">
      <div class="flex items-baseline justify-between gap-4">
        <p class="min-w-0 text-p-base-medium text-ink-gray-9"><Rich :text="bar.label" /></p>
        <p class="min-w-0 text-right text-p-base tabular-nums text-ink-gray-7"><Rich :text="bar.text ?? bar.value.toLocaleString('en')" /></p>
      </div>
      <div v-if="total || bar.value > 0" class="mt-1.5 h-3 overflow-hidden rounded-full" :class="total && 'bg-surface-gray-3'" aria-hidden="true">
        <div class="h-full rounded-full" :class="bar.mark ? 'bg-surface-red-6' : 'bg-surface-gray-7'" :style="{ width: width(bar.value) }" />
      </div>
      <p v-if="bar.note" class="mt-1.5 text-p-sm text-ink-gray-6"><Rich :text="bar.note" /></p>
    </li>
  </ul>
</template>
