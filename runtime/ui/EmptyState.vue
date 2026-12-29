<script setup lang="ts">
// Nothing here: what is missing, and the one thing to do about it. The plain one looks like frappe-ui's own EmptyState
// (frappe-ui#1424), and will be it once that ships. `art` is for a page nobody has used yet: a picture of what it will hold.
import EmptyArt from './EmptyArt.vue'
import type { Art } from './art'
import { addStyles } from './styles'
withDefaults(defineProps<{ icon?: string; title: string; text?: string; art?: Art }>(), { icon: 'lucide-inbox' })
addStyles()
</script>

<template>
  <div data-short data-empty class="flex flex-col items-center px-6 text-center">
    <EmptyArt v-if="art" :art="art" :icon="icon" class="mb-3" />
    <span v-else class="mb-3 grid size-9 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5" aria-hidden="true"><span :class="icon" class="size-4.5" /></span>
    <p class="text-balance" :class="art ? 'text-p-lg-semibold text-ink-gray-9' : 'text-p-base-medium text-ink-gray-8'">{{ title }}</p>
    <p v-if="text" class="mt-1 max-w-sm text-balance" :class="art ? 'text-p-base text-ink-gray-6' : 'text-p-sm text-ink-gray-5'">{{ text }}</p>
    <div v-if="$slots.default" class="mt-4 flex flex-wrap items-center justify-center gap-2"><slot /></div>
  </div>
</template>
