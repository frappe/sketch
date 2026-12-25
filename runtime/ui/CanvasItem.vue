<script setup lang="ts">
// One thing on a Canvas: a table, a seat, a parking spot, a room, a person in a chart. A frappe-ui Button, tinted by
// its state or white without one, with no border: only the picked one has a ring. Its place and size are the class or
// style you give it; a round one is a circle whatever box it is given.
import { Button } from 'frappe-ui'
import type { Tone } from './tones'
defineProps<{ title?: string; sub?: string; note?: string; icon?: string; tone?: Tone; round?: boolean; selected?: boolean; disabled?: boolean }>()
</script>

<template>
  <div data-canvas-item :data-round="round || undefined" class="grid min-h-8 min-w-8" :style="{ '--fill': tone ? `var(--surface-${tone}-2)` : 'var(--surface-base)' }">
    <Button
      variant="subtle" :disabled="disabled" :aria-pressed="selected || undefined" :label="[title, sub].filter(Boolean).join(', ')"
      class="!min-w-0 !bg-[var(--fill)] !p-1.5 transition-shadow hover:shadow-sm disabled:opacity-60 [&>span]:min-w-0 [&>span]:max-w-full"
      :class="[round ? '!size-[min(100cqw,100cqh)] !rounded-full' : '!h-full !w-full !rounded-5', selected && 'ring-2 ring-[var(--outline-gray-9)]']"
    >
      <slot>
        <span class="flex min-w-0 flex-col items-center gap-0.5 text-center leading-tight">
          <span v-if="icon" :class="icon" class="size-4 shrink-0" aria-hidden="true" />
          <span v-if="title" class="max-w-full truncate text-base-medium text-ink-gray-9">{{ title }}</span>
          <span v-if="sub" class="max-w-full truncate text-sm text-ink-gray-7">{{ sub }}</span>
          <span v-if="note" class="max-w-full truncate text-xs text-ink-gray-6">{{ note }}</span>
        </span>
      </slot>
    </Button>
  </div>
</template>
