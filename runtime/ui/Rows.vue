<script setup lang="ts" generic="T">
// Rows of things to read or act on, inside a Panel (`flush`) or on the page. Each row is a <Row>.
// On the page a line parts the rows. Inside a card or the side column, which have lines of their own, space does it.
import { List } from 'frappe-ui/list'
import { useGround } from './surfaces'
defineProps<{ items: T[]; compact?: boolean }>()
const ground = useGround()
</script>

<template>
  <List data-rows :divider="ground ? 'none' : undefined" class="list-gap-3 list-row-px-3" :row-height="compact ? 44 : 56">
    <template v-for="(item, index) in items" :key="(item as any)?.id ?? index"><slot :item="item" :index="index" /></template>
  </List>
</template>
