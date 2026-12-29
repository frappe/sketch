<script setup lang="ts">
// What starts a row of the phone's sheets: a face, a logo or an icon, all in one 20px box so the labels line up.
import Mark from './Mark.vue'
import type { NavItem } from './nav'
defineProps<{ item: Partial<NavItem> }>()
</script>

<template>
  <span class="grid size-5 shrink-0 place-items-center">
    <Mark v-if="item.company || item.person" :company="item.company" :person="item.person" size="sm" />
    <span v-else :class="item.icon ?? 'lucide-circle'" class="size-5 text-ink-gray-6" aria-hidden="true" />
  </span>
</template>
