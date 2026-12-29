<script setup lang="ts">
// One filter: a button that shows its value. A short list is a Select, a long one a Combobox with a search, and one
// that takes several values a MultiSelect.
import { computed } from 'vue'
import { Button, Combobox, MultiSelect, Select } from 'frappe-ui'
import Mark from './Mark.vue'
import type { Filter } from './filters'

const props = defineProps<{ filter: Filter }>()
const model = defineModel<string | string[]>()
const LONG = 8

const options = computed(() => props.filter.options.map((o) => (typeof o === 'string' ? { label: o, value: o } : o)))
const any = computed(() => ({ label: `Any ${props.filter.label.toLowerCase()}`, value: '' }))
const several = computed({
  get: () => [model.value ?? []].flat(),
  set: (values) => { model.value = values.length ? values : undefined },
})
const one = computed({
  get: () => several.value[0] ?? null,
  set: (value) => { model.value = value || undefined },
})
const chosen = computed(() => options.value.filter((o) => several.value.includes(o.value)))
const label = computed(() => chosen.value.length > 1 ? `${props.filter.label} · ${chosen.value.length}` : chosen.value[0]?.label ?? props.filter.label)
const look = computed(() => (chosen.value.length ? 'subtle' : 'outline'))

const people = computed(() => props.filter.person ?? props.filter.icon === 'lucide-user')
const isPerson = (option: { value: unknown }) => people.value && !!option.value && !/^(unassigned|nobody|none|me|no .*)$/i.test(String(option.value))
const face = computed(() => (chosen.value.length === 1 && isPerson(chosen.value[0]) ? chosen.value[0].label : undefined))
const opener = (open: boolean) => ({ 'data-state': open ? 'open' : 'closed', 'aria-expanded': open, 'aria-haspopup': 'listbox' as const })
</script>

<template>
  <MultiSelect v-if="filter.multiple" v-model="several" :options="options" :placeholder="`Search ${filter.label.toLowerCase()}`">
    <template #trigger="{ open }">
      <Button v-bind="opener(open)" :variant="look" :label="label" :icon-left="face ? undefined : filter.icon" icon-right="lucide-chevron-down">
        <template v-if="face" #prefix><Mark :person="face" size="sm" class="!size-4" /></template>
      </Button>
    </template>
    <template v-if="people" #item-prefix="{ item }"><Mark v-if="isPerson(item)" :person="item.label" size="sm" class="!size-4" /><span v-else :class="item.value ? 'lucide-circle-dashed' : 'lucide-users'" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
  </MultiSelect>
  <Combobox v-else-if="options.length > LONG" v-model="one" trigger="button" :options="[any, ...options]" :placeholder="`Search ${filter.label.toLowerCase()}`">
    <template #trigger="{ open }">
      <Button v-bind="opener(open)" :variant="look" :label="label" :icon-left="face ? undefined : filter.icon" icon-right="lucide-chevron-down">
        <template v-if="face" #prefix><Mark :person="face" size="sm" class="!size-4" /></template>
      </Button>
    </template>
    <template v-if="people" #item-prefix="{ item }"><Mark v-if="isPerson(item)" :person="item.label" size="sm" class="!size-4" /><span v-else :class="item.value ? 'lucide-circle-dashed' : 'lucide-users'" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
  </Combobox>
  <Select v-else v-model="one" :options="[any, ...options]" :variant="look" :placeholder="filter.label" side="bottom" align="start" class="!text-ink-gray-8">
    <template #trigger>
      <Mark v-if="face" :person="face" size="sm" class="!size-4" />
      <span v-else-if="filter.icon" :class="filter.icon" class="size-4 shrink-0" aria-hidden="true" />
      <span class="truncate leading-tighter">{{ label }}</span>
      <span class="lucide-chevron-down size-4 shrink-0" aria-hidden="true" />
    </template>
    <template v-if="people" #item-prefix="{ item }"><Mark v-if="isPerson(item)" :person="item.label" size="sm" class="!size-4" /><span v-else :class="item.value ? 'lucide-circle-dashed' : 'lucide-users'" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
  </Select>
</template>
