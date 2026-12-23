<script setup lang="ts">
// One framed topic: a title with one line under it, then its content. `flush` lets rows run to the edge.
// A Chart or a Goal is a Panel too: put inside another one, it gives up its own frame.
import { inject, provide } from 'vue'
import { Button } from 'frappe-ui'
defineProps<{ title?: string; sub?: string; icon?: string; count?: number | string; to?: string; toLabel?: string; flush?: boolean }>()
const nested = inject('sketch-ui-panel', false)
provide('sketch-ui-panel', true)
</script>

<template>
  <section class="flex min-w-0 flex-col" :class="nested ? '[&:not(:first-child)]:mt-5' : 'rounded-6 border border-outline-gray-2 bg-surface-base'">
    <header v-if="title || $slots.actions" class="flex shrink-0 items-start gap-3" :class="nested ? 'pb-3' : sub ? 'ps-4 pe-3 pt-4 pb-3.5' : 'min-h-[3.25rem] ps-4 pe-3 pt-4 pb-3'">
      <div class="min-w-0 flex-1">
        <h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9">
          <span v-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" /><span class="truncate">{{ title }}</span>
          <span v-if="count !== undefined" class="text-base font-normal tabular-nums text-ink-gray-5">{{ count }}</span>
        </h2>
        <p v-if="sub" class="mt-1.5 text-base text-ink-gray-5">{{ sub }}</p>
      </div>
      <div class="-my-1.5 flex shrink-0 items-center gap-1">
        <slot name="actions" />
        <Button v-if="to" variant="ghost" :route="to" :label="toLabel ?? 'View all'" icon-right="lucide-chevron-right" />
      </div>
    </header>
    <div class="flex min-w-0 flex-1 flex-col" :class="nested ? '' : flush ? 'px-1 pb-1' : title ? 'px-4 pb-4' : 'p-4'"><slot /></div>
    <footer v-if="$slots.footer" class="border-t border-outline-gray-1 px-4 py-3"><slot name="footer" /></footer>
  </section>
</template>
