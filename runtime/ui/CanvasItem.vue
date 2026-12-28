<script setup lang="ts">
// One thing on a Canvas: a table, a seat, a parking spot, a room, a person in a chart. A frappe-ui Button, tinted by
// its state or white without one, with no border: only the picked one has a ring. Its place and size are the class or
// style you give it; a round one is a circle whatever box it is given.
import { computed, useTemplateRef } from 'vue'
import { useElementSize } from '@vueuse/core'
import { Button } from 'frappe-ui'
import type { Tone } from './tones'
const props = defineProps<{ title?: string; sub?: string; note?: string; fact?: string | number; icon?: string; tone?: Tone; round?: boolean; selected?: boolean; disabled?: boolean }>()
// With room it reads like a small card: its name and `fact` along the top, who is there at the foot. A small one is centred.
const { width, height } = useElementSize(useTemplateRef<HTMLElement>('box'))
const roomy = computed(() => !props.round && width.value >= 104 && height.value >= 76)
</script>

<template>
  <div ref="box" data-canvas-item :data-round="round || undefined" class="grid min-h-8 min-w-8" :style="{ '--fill': tone ? `var(--surface-${tone}-2)` : 'var(--surface-base)' }">
    <Button
      variant="subtle" :disabled="disabled" :aria-pressed="selected || undefined" :label="[title, sub].filter(Boolean).join(', ')"
      class="!min-w-0 !bg-[var(--fill)] !p-1.5 transition-shadow hover:shadow-sm disabled:opacity-60 [&>span]:min-w-0 [&>span]:max-w-full"
      :class="[round ? '!size-[min(100cqw,100cqh)] !rounded-full' : '!h-full !w-full !rounded-5', roomy && '!p-3 [&>span]:h-full [&>span]:w-full', selected && 'ring-2 ring-[var(--outline-gray-9)]']"
    >
      <slot>
        <span v-if="roomy" class="flex h-full w-full min-w-0 flex-col text-start leading-tight">
          <span class="flex items-center gap-1.5"><span v-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" /><span class="truncate text-base-semibold text-ink-gray-9">{{ title }}</span><span v-if="fact !== undefined" class="ms-auto shrink-0 text-sm tabular-nums text-ink-gray-6">{{ fact }}</span></span>
          <span v-if="sub" class="mt-auto truncate pt-2 text-base text-ink-gray-8">{{ sub }}</span>
          <span v-if="note" class="mt-1 truncate text-sm text-ink-gray-6" :class="!sub && 'mt-auto'">{{ note }}</span>
        </span>
        <span v-else class="flex min-w-0 flex-col items-center gap-0.5 text-center leading-tight">
          <span v-if="icon" :class="icon" class="size-4 shrink-0" aria-hidden="true" />
          <span v-if="title" class="max-w-full truncate text-base-medium text-ink-gray-9">{{ title }}</span>
          <span v-if="sub" class="max-w-full truncate text-sm text-ink-gray-7">{{ sub }}</span>
          <span v-if="note" class="max-w-full truncate text-xs text-ink-gray-6">{{ note }}</span>
        </span>
      </slot>
    </Button>
  </div>
</template>
