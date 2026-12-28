<script setup lang="ts">
import { computed } from 'vue'

// Newsreader sits one step below the Inter size it replaces: 28 for 32, 20 for 24, 17 for 18.
const props = defineProps<{ level: 1 | 2 | 3; size?: string }>()
const type = computed(() => props.size ?? { 1: 'text-6xl', 2: 'text-3xl', 3: 'text-xl' }[props.level])
</script>

<template>
  <component :is="`h${level}`" class="page-heading text-balance text-ink-gray-9" :class="type"><slot /></component>
</template>
