<script setup lang="ts" generic="T">
// Rows of things to read or act on, inside a Panel (`flush`) or on the page. Each row is a <Row>.
import { List } from 'frappe-ui/list'
defineProps<{ items: T[]; compact?: boolean }>()
</script>

<template>
  <!-- Two Rows in one panel read as one list: the second opens with the divider its rows have. -->
  <List data-rows class="list-gap-3 list-row-px-3 [[data-rows]+&]:before:ms-14 [[data-rows]+&]:before:me-3 [[data-rows]+&]:before:block [[data-rows]+&]:before:border-t [[data-rows]+&]:before:border-outline-gray-1 [[data-rows]+&]:before:content-['']" :row-height="compact ? 44 : 56">
    <template v-for="(item, index) in items" :key="(item as any)?.id ?? index"><slot :item="item" :index="index" /></template>
  </List>
</template>
