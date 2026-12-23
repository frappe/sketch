<script setup lang="ts">
// Overlapping faces, with "+3" for the rest.
import { computed } from 'vue'
import { Tooltip } from 'frappe-ui'
import Mark from './Mark.vue'
const props = withDefaults(defineProps<{ names: string[]; max?: number; size?: 'sm' | 'md' | 'lg' }>(), { max: 3, size: 'md' })
const shown = computed(() => props.names.slice(0, props.max))
const RING = { sm: 'size-5', md: 'size-6', lg: 'size-8' }
</script>

<template>
  <span class="flex shrink-0 items-center">
    <Tooltip v-for="(name, i) in shown" :key="name" :text="name">
      <span class="flex rounded-full ring-2 ring-[var(--surface-base)]" :class="i && '-ms-1.5'"><Mark :person="name" :size="size" /></span>
    </Tooltip>
    <span v-if="names.length > max" :class="RING[size]" class="-ms-1.5 grid place-items-center rounded-full bg-surface-gray-3 text-2xs text-ink-gray-7 ring-2 ring-[var(--surface-base)]">+{{ names.length - max }}</span>
  </span>
</template>
