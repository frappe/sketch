<script setup lang="ts">
import Mark from './Mark.vue'
defineProps<{ icon?: string; title: string; text?: string }>()
</script>

<template>
  <div data-short class="flex flex-col items-center px-4 py-20 text-center">
    <Mark :icon="icon ?? 'lucide-inbox'" size="2xl" />
    <p class="mt-4 text-lg-semibold text-ink-gray-9">{{ title }}</p>
    <p v-if="text" class="mt-1.5 max-w-xs text-p-base text-ink-gray-6">{{ text }}</p>
    <div v-if="$slots.default" class="mt-5 flex gap-2"><slot /></div>
  </div>
</template>
