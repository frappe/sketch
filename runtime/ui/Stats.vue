<script setup lang="ts">
// The few numbers that matter, in one framed strip.
export type Stat = { label: string; value: number | string; format?: any; delta?: number; deltaFormat?: any; caption?: string; upIsGood?: boolean; icon?: string }
defineProps<{ items: Stat[] }>()
const COLS: Record<number, string> = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 4: 'lg:grid-cols-4', 5: 'lg:grid-cols-5' }
</script>

<template>
  <div class="grid grid-cols-2 gap-px overflow-hidden rounded-6 border border-outline-gray-2 bg-[var(--outline-gray-1)]" :class="COLS[items.length] ?? 'lg:grid-cols-4'">
    <div v-for="s in items" :key="s.label" class="min-w-0 bg-surface-base px-4 py-3.5">
      <div class="flex items-center gap-1.5 text-sm text-ink-gray-6">
        <span v-if="s.icon" :class="s.icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
        <span class="truncate">{{ s.label }}</span>
      </div>
      <div class="mt-2 truncate text-3xl-semibold tabular-nums text-ink-gray-9">{{ s.value }}</div>
      <div v-if="s.delta !== undefined || s.caption" class="mt-2 flex min-w-0 items-center gap-1 text-sm">
        <template v-if="s.delta">
          <span :class="[s.delta > 0 ? 'lucide-arrow-up-right' : 'lucide-arrow-down-right', (s.delta > 0) === (s.upIsGood ?? true) ? 'text-ink-green-6' : 'text-ink-red-6']" class="size-3.5 shrink-0" aria-hidden="true" />
          <span class="shrink-0 tabular-nums" :class="(s.delta > 0) === (s.upIsGood ?? true) ? 'text-ink-green-6' : 'text-ink-red-6'">{{ Math.abs(s.delta) }}%</span>
        </template>
        <span class="truncate text-ink-gray-5">{{ s.caption }}</span>
      </div>
    </div>
  </div>
</template>
