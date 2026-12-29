<script setup lang="ts">
// The line above a list or grid: views on the left, search and filters, then a control such as the sort.
import { Fragment, useSlots, type VNode } from 'vue'
import { TabButtons, TextInput } from 'frappe-ui'
import FilterButton from './Filter.vue'
import type { Filter } from './filters'
import { addStyles } from './styles'
defineProps<{ tabs?: { label: string; value: string; count?: number }[]; placeholder?: string; filters?: Filter[] }>()
const tab = defineModel<string>('tab')
const query = defineModel<string>('query')
const picked = defineModel<Record<string, any>>('picked', { default: () => ({}) })
addStyles()

// The right edge is for controls. Words there ("3 waiting too long") are not read, so they are left out.
const slots = useSlots()
const isControl = (node: VNode) => typeof node.type === 'object' || typeof node.type === 'function'
const flat = (nodes: VNode[]): VNode[] => nodes.flatMap((node) => (node.type === Fragment ? flat(node.children as VNode[]) : node))
const Controls = () => flat(slots.default?.() ?? []).filter(isControl)
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <TabButtons v-if="tabs" v-model="tab" :options="tabs.map((t) => ({ label: t.label, value: t.value }))" />
    <TextInput v-if="placeholder" v-model="query" :placeholder="placeholder" class="w-56 max-sm:order-last max-sm:w-full">
      <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
    </TextInput>
    <FilterButton v-for="f in filters" :key="f.key" :filter="f" :model-value="picked[f.key]" @update:model-value="picked = { ...picked, [f.key]: $event }" />
    <div class="ms-auto flex items-center gap-2 empty:hidden"><Controls /></div>
  </div>
</template>
