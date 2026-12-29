<script setup lang="ts">
import { computed } from 'vue'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow } from 'frappe-ui/list'

// The table every Page gets: 14px text, 40px rows that grow with their text, numbers on the right.
// On a phone the first column goes above the others as the row's name, so what is compared stays side by side. Only a
// table with more than three others scrolls sideways there.
const props = defineProps<{ columns: { label: string; width: string; number?: boolean }[]; rows: (string | number)[][] }>()
const widths = computed(() => {
  const all = props.columns.map((c) => c.width)
  return { base: all.length > 1 ? all.slice(1) : all, sm: all }
})
const wide = computed(() => props.columns.length > 4)
const named = computed(() => props.columns.length > 1)
</script>

<template>
  <div class="overflow-x-auto">
    <List :columns="widths" :class="wide && 'min-w-[560px]'">
      <ListHeader>
        <ListHeaderCell
          v-for="(c, i) in columns"
          :key="c.label"
          :class="[c.number && 'justify-end', named && i === 0 && 'max-sm:sr-only']"
        >{{ c.label }}</ListHeaderCell>
      </ListHeader>
      <!-- By position: two rows may start with the same words. -->
      <ListRow v-for="(row, r) in rows" :key="r" :value="String(r)" class="min-h-10 py-1.5">
        <ListCell
          v-for="(cell, i) in row"
          :key="i"
          class="text-base max-sm:items-start"
          :class="[
            i === 0 ? 'text-ink-gray-9' : 'text-ink-gray-7',
            named && i === 0 && 'max-sm:col-span-full max-sm:pb-1 max-sm:text-base-medium',
            columns[i]?.number && 'justify-end tabular-nums',
          ]"
        >
          {{ cell }}
        </ListCell>
      </ListRow>
    </List>
  </div>
</template>
