<script setup lang="ts">
import { List, ListCell, ListHeader, ListHeaderCell, ListRow } from 'frappe-ui/list'

// The table every Page gets: 14px text, 40px rows that grow with their text, numbers on the right.
defineProps<{ columns: { label: string; width: string; number?: boolean }[]; rows: (string | number)[][] }>()
</script>

<template>
  <div class="overflow-x-auto">
    <List :columns="columns.map((c) => c.width)" class="min-w-[560px]">
      <ListHeader>
        <ListHeaderCell v-for="c in columns" :key="c.label" :class="c.number && 'justify-end'">{{ c.label }}</ListHeaderCell>
      </ListHeader>
      <!-- By position: two rows may start with the same words. -->
      <ListRow v-for="(row, r) in rows" :key="r" :value="String(r)" class="min-h-10 py-1.5">
        <ListCell
          v-for="(cell, i) in row"
          :key="i"
          class="text-base"
          :class="[i === 0 ? 'text-ink-gray-9' : 'text-ink-gray-7', columns[i]?.number && 'justify-end tabular-nums']"
        >
          {{ cell }}
        </ListCell>
      </ListRow>
    </List>
  </div>
</template>
