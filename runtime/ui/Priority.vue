<script setup lang="ts">
// Priority as signal bars, the way trackers show it: urgent is the one that stands out.
import { computed } from 'vue'
const props = defineProps<{ label: string; iconOnly?: boolean }>()
const level = computed(() => (/urgent|critical|p0/i.test(props.label) ? 4 : /high|p1/i.test(props.label) ? 3 : /medium|normal|p2/i.test(props.label) ? 2 : /low|p3/i.test(props.label) ? 1 : 0))
</script>

<template>
  <span class="inline-flex min-w-0 items-center gap-2 text-base text-ink-gray-8" :title="iconOnly ? label : undefined">
    <span v-if="level === 4" class="lucide-circle-alert size-4 shrink-0 text-ink-red-6" aria-hidden="true" />
    <svg v-else viewBox="0 0 16 16" class="size-4 shrink-0 text-ink-gray-7" aria-hidden="true"><rect v-for="n in 3" :key="n" :x="n * 4 - 2" :y="12 - n * 3" width="2.5" :height="n * 3 + 1" rx="0.75" fill="currentColor" :opacity="n <= level ? 1 : 0.25" /></svg>
    <span :class="iconOnly ? 'sr-only' : 'truncate'">{{ label }}</span>
  </span>
</template>
