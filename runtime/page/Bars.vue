<script setup lang="ts">
import { computed } from 'vue'
import { BLUE, RED } from './colours'
import Rich from './Rich.vue'

// Amounts of named things against each other. `mark` turns one bar red. `total` draws each bar as a share of it.
const props = defineProps<{ bars: { label: string; value: number; text?: string; note?: string; mark?: boolean }[]; total?: number }>()
const most = computed(() => props.total || Math.max(...props.bars.map((b) => b.value)))
const words = (b: { value: number; text?: string }) => b.text ?? b.value.toLocaleString('en')
// The longest bar leaves room for the longest number after it, up to half of the row. Past that the words wrap.
const room = computed(() => `min(50%, ${Math.max(...props.bars.map((b) => words(b).length)) + 2}ch)`)
const width = (share: number) => `max(3px, calc((100% - ${room.value}) * ${Math.min(1, share)}))`
</script>

<template>
  <ul class="grid grid-cols-1 gap-y-3.5 text-p-sm sm:grid-cols-[fit-content(14rem)_minmax(0,1fr)] sm:gap-x-4 sm:gap-y-2.5">
    <li v-for="(bar, i) in bars" :key="i" class="max-sm:space-y-1 sm:contents">
      <div class="min-w-0 sm:min-w-40">
        <p class="text-ink-gray-8"><Rich :text="bar.label" /></p>
        <p v-if="bar.note" class="text-ink-gray-6"><Rich :text="bar.note" /></p>
      </div>
      <div class="flex min-w-0 gap-2">
        <!-- Nothing is no bar, or an empty share. Anything more is one a person can see. -->
        <div v-if="total" class="h-5 shrink-0 overflow-hidden rounded-r-[4px] bg-surface-gray-2" :style="{ width: width(1) }" aria-hidden="true">
          <div v-if="bar.value > 0" class="h-full min-w-[3px] rounded-r-[4px]" :class="bar.mark ? RED : BLUE" :style="{ width: `${Math.min(100, (bar.value / total) * 100)}%` }" />
        </div>
        <div v-else-if="bar.value > 0" class="h-5 shrink-0 rounded-r-[4px]" :class="bar.mark ? RED : BLUE" :style="{ width: width(bar.value / most) }" aria-hidden="true" />
        <p class="min-w-0 tabular-nums text-ink-gray-7"><Rich :text="words(bar)" /></p>
      </div>
    </li>
  </ul>
</template>
