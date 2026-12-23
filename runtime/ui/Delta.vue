<script setup lang="ts">
// A change since last time: green when it is good news, red when it is not.
withDefaults(defineProps<{ value: number; upIsGood?: boolean }>(), { upIsGood: true })
</script>

<template>
  <span class="text-base-medium tabular-nums" :class="value > 0 === upIsGood ? 'text-ink-green-6' : 'text-ink-red-6'">
    <span :class="value > 0 ? 'lucide-arrow-up-right' : 'lucide-arrow-down-right'" class="me-0.5 inline-block size-4 align-[-3px]" aria-hidden="true" />{{ Math.abs(value) }}%
  </span>
</template>
