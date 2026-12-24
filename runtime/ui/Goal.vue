<script setup lang="ts">
// How far along a target is: the two figures, a thick bar, and a mark where it should stand today (`pace`).
import { computed } from 'vue'
import Panel from './Panel.vue'
import { printer, type Format } from './formats'
import type { Surface } from './surfaces'
const props = withDefaults(defineProps<{ title: string; sub?: string; value: number; target: number; pace?: number; paceLabel?: string; format?: Format; currency?: string; to?: string; surface?: Surface }>(), { surface: 'outline' })
const print = computed(() => printer(props.format, false, props.currency))
const at = (n: number) => `${Math.min(100, Math.max(0, (n / (props.target || 1)) * 100))}%`
</script>

<template>
  <Panel :title="title" :sub="sub" :to="to" :surface="surface" data-short>
    <div class="flex items-baseline gap-1.5 tabular-nums"><span class="text-2xl-semibold text-ink-gray-9">{{ print(value) }}</span><span class="text-base text-ink-gray-5">of {{ print(target) }}</span><span class="ms-auto text-base text-ink-gray-7">{{ Math.round((value / (target || 1)) * 100) }}%</span></div>
    <div class="relative mt-4" role="progressbar" :aria-valuenow="value" :aria-valuemax="target">
      <div class="h-3 overflow-hidden rounded-2 bg-surface-gray-2"><div class="h-full rounded-2 bg-[var(--chart-sequential-1)]" :style="{ width: at(value) }" /></div>
      <span v-if="pace !== undefined" class="absolute -inset-y-1.5 w-0.5 rounded-full bg-surface-gray-10 ring-2 ring-[var(--ground,var(--surface-base))]" :style="{ insetInlineStart: at(pace) }" aria-hidden="true" />
    </div>
    <p v-if="pace !== undefined" class="mt-3.5 flex items-center gap-2 text-sm text-ink-gray-6"><span class="h-3 w-0.5 rounded-full bg-surface-gray-10" aria-hidden="true" />{{ paceLabel ?? 'Where you should be today' }}: <span class="tabular-nums text-ink-gray-8">{{ print(pace) }}</span></p>
    <slot />
  </Panel>
</template>
