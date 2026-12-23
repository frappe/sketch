<script setup lang="ts">
// One framed topic: a header line, then its content. `flush` lets rows and charts run to the edge.
import { Button } from 'frappe-ui'
defineProps<{ title?: string; icon?: string; count?: number | string; to?: string; toLabel?: string; flush?: boolean }>()
</script>

<template>
  <section class="flex min-w-0 flex-col rounded-6 border border-outline-gray-2 bg-surface-base">
    <header v-if="title || $slots.actions" class="flex min-h-12 shrink-0 items-center gap-2 ps-4 pe-2">
      <span v-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
      <h2 class="truncate text-base-semibold text-ink-gray-9">{{ title }}</h2>
      <span v-if="count !== undefined" class="text-base tabular-nums text-ink-gray-5">{{ count }}</span>
      <div class="ms-auto flex shrink-0 items-center gap-1">
        <slot name="actions" />
        <Button v-if="to" variant="ghost" :route="to" :label="toLabel ?? 'View all'" icon-right="lucide-chevron-right" />
      </div>
    </header>
    <div class="min-w-0 flex-1" :class="flush ? 'px-1 pb-1' : title ? 'px-4 pb-4' : 'p-4'"><slot /></div>
    <footer v-if="$slots.footer" class="border-t border-outline-gray-1 px-4 py-3"><slot name="footer" /></footer>
  </section>
</template>
