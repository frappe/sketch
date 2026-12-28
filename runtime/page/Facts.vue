<script setup lang="ts">
import Rich from './Rich.vue'

// Numbers or terms on the left, what they mean on the right.
defineProps<{ rows: { value: string | number; label: string; note?: string }[] }>()
const isNumber = (value: string | number) => /^[~$€₹<>+-]?\d/.test(String(value))
</script>

<template>
  <dl class="divide-y divide-outline-gray-1 border-y border-outline-gray-1">
    <div v-for="(row, i) in rows" :key="i" class="grid grid-cols-[minmax(84px,160px)_minmax(0,1fr)] items-baseline gap-x-5 py-3">
      <dt class="min-w-0 tabular-nums text-ink-gray-9" :class="isNumber(row.value) ? 'text-2xl-semibold' : 'text-p-base-medium'"><Rich :text="String(row.value)" /></dt>
      <dd class="min-w-0">
        <p class="text-p-base text-ink-gray-8"><Rich :text="row.label" /></p>
        <p v-if="row.note" class="text-p-sm text-ink-gray-6"><Rich :text="row.note" /></p>
      </dd>
    </div>
  </dl>
</template>
