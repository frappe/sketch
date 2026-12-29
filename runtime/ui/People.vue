<script setup lang="ts">
// Overlapping faces, with "+3" for the rest.
import { computed } from 'vue'
import { Avatar, Tooltip } from 'frappe-ui'
import Mark from './Mark.vue'
const props = withDefaults(defineProps<{ names: string[]; max?: number; size?: 'sm' | 'md' | 'lg' }>(), { max: 3, size: 'md' })
const shown = computed(() => props.names.slice(0, props.max))
const SIZE = { sm: 'sm', md: 'md', lg: 'xl' } as const
</script>

<template>
  <span class="flex shrink-0 items-center">
    <Tooltip v-for="(name, i) in shown" :key="name" :text="name">
      <span class="flex rounded-full ring-2 ring-[var(--surface-base)]" :class="i && '-ms-1.5'"><Mark :person="name" :size="size" /></span>
    </Tooltip>
    <Avatar v-if="names.length > max" :size="SIZE[size]" class="-ms-1.5 ring-2 ring-[var(--surface-base)]"><span class="grid size-full place-items-center whitespace-nowrap text-2xs">+{{ names.length - max }}</span></Avatar>
  </span>
</template>
