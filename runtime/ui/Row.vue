<script setup lang="ts">
// One row: a face, logo or icon, a title with one line under it, and one thing at the end (#end).
import { ListCell, ListRow } from 'frappe-ui/list'
import Mark from './Mark.vue'
import type { Tone } from './tones'
defineProps<{ title: string; sub?: string; to?: string; person?: string; company?: string; icon?: string; image?: string; tone?: Tone; strong?: boolean; onClick?: () => void }>()
</script>

<template>
  <ListRow v-bind="{ ...(to ? { route: to } : {}), ...(onClick ? { onClick } : {}) }">
    <ListCell>
      <slot name="mark"><Mark v-if="person || company || icon || image" :person="person" :company="company" :icon="icon" :image="image" :tone="tone" size="lg" /></slot>
    </ListCell>
    <ListCell>
      <div class="min-w-0 flex-1">
        <div class="truncate" :class="strong === false ? 'text-base text-ink-gray-8' : 'text-base-medium text-ink-gray-9'">{{ title }}</div>
        <div v-if="sub" class="mt-1 truncate text-sm text-ink-gray-6">{{ sub }}</div>
      </div>
    </ListCell>
    <ListCell><div class="flex items-center justify-end gap-3 text-base tabular-nums text-ink-gray-7"><slot name="end" /></div></ListCell>
  </ListRow>
</template>
