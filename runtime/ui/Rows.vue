<script setup lang="ts" generic="T">
// Rows of things to read or act on, inside a Panel (`flush`) or on the page. Each row is a <Row>.
import { List } from 'frappe-ui/list'
defineProps<{ items: T[]; compact?: boolean }>()
</script>

<template>
  <List class="list-gap-3 list-row-px-3" :row-height="compact ? 44 : 56">
    <template v-for="(item, index) in items" :key="(item as any)?.id ?? index"><slot :item="item" :index="index" /></template>
  </List>
</template>
