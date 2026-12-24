<script setup lang="ts">
// Pick one from a few options that need more than a word each: a plan, a room, a time, a delivery method.
import { Radio, RadioGroup } from 'frappe-ui'
import Mark from './Mark.vue'
import { useSurface } from './surfaces'
import type { Tone } from './tones'
defineProps<{ options: { value: string; title: string; text?: string; end?: string; icon?: string; tone?: Tone; person?: string; company?: string; disabled?: boolean }[]; columns?: 1 | 2 | 3 }>()
const value = defineModel<string>()
const { drawn, card, hover } = useSurface()
const COLS = { 1: '', 2: 'sm:[&>[role=radiogroup]]:grid-cols-2', 3: 'sm:[&>[role=radiogroup]]:grid-cols-3' }
</script>

<template>
  <RadioGroup v-model="value" :orientation="(columns ?? 1) > 1 ? 'horizontal' : 'vertical'" class="[&>[role=radiogroup]]:!grid [&>[role=radiogroup]]:!items-stretch [&>[role=radiogroup]]:!gap-2" :class="COLS[columns ?? 1]">
    <!-- The whole card is the radio: its ring says it is picked, so Radio's own circle is hidden. -->
    <Radio
      v-for="o in options" :key="o.value" :value="o.value" :disabled="o.disabled" :data-ground="value === o.value ? 'base' : drawn"
      class="min-w-0 !rounded-6 p-3 disabled:opacity-50 [&>span:first-child]:hidden [&>span:last-child]:w-full [&_[data-slot=label]]:w-full"
      :class="[o.text ? '!items-start' : '!items-center', value === o.value ? 'bg-surface-base ring-[1.5px] ring-[var(--outline-gray-8)]' : [card, !o.disabled && hover]]"
    >
      <template #label>
        <span class="flex min-w-0 gap-3" :class="o.text ? 'items-start' : 'items-center'">
          <Mark v-if="o.icon || o.person || o.company" :icon="o.icon" :tone="o.tone" :person="o.person" :company="o.company" size="lg" />
          <span class="min-w-0 flex-1"><span class="block truncate text-base-medium text-ink-gray-9">{{ o.title }}</span><span v-if="o.text" class="mt-1 block text-p-sm text-ink-gray-6">{{ o.text }}</span></span>
          <span v-if="o.end" class="shrink-0 text-base-medium tabular-nums text-ink-gray-7">{{ o.end }}</span>
        </span>
      </template>
    </Radio>
  </RadioGroup>
</template>
