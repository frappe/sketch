<script setup lang="ts">
// The line above a list or grid: views on the left, search and filters, then a control such as the sort.
import { Fragment, useSlots, type VNode } from 'vue'
import { TabButtons, TextInput } from 'frappe-ui'
import FilterButton from './Filter.vue'
import type { Filter } from './filters'
defineProps<{ tabs?: { label: string; value: string; count?: number }[]; placeholder?: string; filters?: Filter[] }>()
const tab = defineModel<string>('tab')
const query = defineModel<string>('query')
const picked = defineModel<Record<string, any>>('picked', { default: () => ({}) })

// The right edge is for controls. Words there ("3 waiting too long") are not read, so they are left out.
const slots = useSlots()
// A control in a box of its own (a <div> around two buttons) keeps its box.
const NATIVE = new Set(['a', 'button', 'input', 'select', 'textarea'])
// On a phone the tabs fill the line in equal parts. A label longer than its part keeps its width, and tabs past the edge
// scroll.
const FILL = 'max-md:w-full max-md:overflow-x-auto max-md:[&_[data-slot=tab-buttons]]:flex max-md:[&_[data-slot=tab-buttons]]:w-full max-md:[&_[data-slot=tab-buttons]]:min-w-max max-md:[&_[data-slot=tab-button]]:min-w-max max-md:[&_[data-slot=tab-button]]:flex-1 max-md:[&_[data-slot=tab-button]>*]:w-full max-md:[&_[role=radiogroup]]:w-full'
const isControl = (node: VNode): boolean => typeof node.type !== 'string'
  ? typeof node.type === 'object' || typeof node.type === 'function'
  : NATIVE.has(node.type) || (Array.isArray(node.children) && flat(node.children as VNode[]).some(isControl))
const flat = (nodes: VNode[]): VNode[] => nodes.filter(Boolean).flatMap((node) => (node.type === Fragment ? flat(node.children as VNode[]) : node))
const Controls = () => flat(slots.default?.() ?? []).filter(isControl)
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <div v-if="tabs" :class="FILL"><TabButtons v-model="tab" :options="tabs.map((t) => ({ label: t.label, value: t.value }))" /></div>
    <TextInput v-if="placeholder" v-model="query" :placeholder="placeholder" class="w-56 max-sm:order-last max-sm:w-full">
      <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
    </TextInput>
    <FilterButton v-for="f in filters" :key="f.key" :filter="f" :model-value="picked[f.key]" @update:model-value="picked = { ...picked, [f.key]: $event }" />
    <div class="ms-auto flex items-center gap-2 empty:hidden"><Controls /></div>
  </div>
</template>
