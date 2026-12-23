<script setup lang="ts">
// The line above a list or grid: views on the left, search and filters, then what the list says about itself.
import { Button, Dropdown, TabButtons, TextInput } from 'frappe-ui'
type Filter = { key: string; label: string; icon?: string; options: string[] }
const props = defineProps<{ tabs?: { label: string; value: string; count?: number }[]; placeholder?: string; filters?: Filter[] }>()
const tab = defineModel<string>('tab')
const query = defineModel<string>('query')
const picked = defineModel<Record<string, string | undefined>>('picked', { default: () => ({}) })
const set = (key: string, value?: string) => { picked.value = { ...picked.value, [key]: value } }
const menu = (f: Filter) => [
  { label: `Any ${f.label.toLowerCase()}`, onClick: () => set(f.key) },
  ...f.options.map((o) => ({ label: o, icon: picked.value[f.key] === o ? 'lucide-check' : undefined, onClick: () => set(f.key, o) })),
]
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <TabButtons v-if="tabs" v-model="tab" :options="tabs.map((t) => ({ label: t.label, value: t.value }))" />
    <TextInput v-if="placeholder" v-model="query" :placeholder="placeholder" class="w-56 max-sm:order-last max-sm:w-full">
      <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
    </TextInput>
    <Dropdown v-for="f in filters" :key="f.key" :options="menu(f)">
      <Button :variant="picked[f.key] ? 'subtle' : 'outline'" :icon-left="f.icon" icon-right="lucide-chevron-down" :label="picked[f.key] ?? f.label" />
    </Dropdown>
    <div class="ms-auto flex items-center gap-2 text-base text-ink-gray-5"><slot /></div>
  </div>
</template>
