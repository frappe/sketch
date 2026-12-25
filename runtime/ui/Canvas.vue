<script setup lang="ts">
// The ground for a thing people look at as a place or a picture: a floor plan, a seat map, a parking level, a diagram,
// a document. Plain gray, straight on the page, so what stands on it is the only thing drawn. One line above it holds
// the areas as tabs and what the colours mean, with their counts. In a Panel it takes the Panel's frame away. The rows
// of a grid on it get their height from styles.ts.
import { computed } from 'vue'
import { TabButtons } from 'frappe-ui'
import { tellGround } from './surfaces'
import { DOT, type Tone } from './tones'
defineProps<{ title?: string; tabs?: { label: string; value: string }[]; legend?: { label: string; tone?: Tone; count?: number | string }[] }>()
const tab = defineModel<string>('tab')
tellGround(computed(() => 'gray'))
</script>

<template>
  <section data-canvas class="flex min-w-0 flex-col">
    <div v-if="tabs || legend || $slots.actions" class="mb-3 flex min-h-7 flex-wrap items-center gap-x-4 gap-y-2">
      <TabButtons v-if="tabs" v-model="tab" :options="tabs" />
      <ul v-if="legend" class="flex flex-wrap items-center gap-x-4 gap-y-1 text-base text-ink-gray-7" :class="tabs && 'sm:ms-auto'">
        <li v-for="l in legend" :key="l.label" class="flex items-center gap-1.5">
          <span class="size-2 rounded-full" :class="l.tone ? DOT[l.tone] : 'bg-surface-base ring-1 ring-inset ring-outline-gray-4'" aria-hidden="true" />{{ l.label }}<span v-if="l.count !== undefined" class="tabular-nums text-ink-gray-5">{{ l.count }}</span>
        </li>
      </ul>
      <div v-if="$slots.actions" class="flex items-center gap-2" :class="!(tabs && legend) && 'ms-auto'"><slot name="actions" /></div>
    </div>
    <div data-ground="gray" class="relative flex min-h-56 min-w-0 flex-1 flex-col overflow-x-auto rounded-6 bg-surface-gray-1 p-5 [&:has(>.absolute)]:min-h-[min(38rem,72dvh)]">
      <h2 v-if="title" class="mb-4 text-base-medium text-ink-gray-6">{{ title }}</h2>
      <slot />
    </div>
  </section>
</template>
