<script setup lang="ts">
// One filter, as frappe-ui draws it: a Select for a short list, a Combobox with a search for a long one, and a
// MultiSelect when it takes several values. It shows the property's name until a value is picked.
import { computed } from 'vue'
import { Combobox, MultiSelect, Select } from 'frappe-ui'
import Mark from './Mark.vue'
import type { Filter } from './filters'

const props = defineProps<{ filter: Filter }>()
const model = defineModel<string | string[]>()
const LONG = 8

const options = computed(() => props.filter.options.map((o) => (typeof o === 'string' ? { label: o, value: o } : o)))
const withAny = computed(() => [{ label: `Any ${props.filter.label.toLowerCase()}`, value: '' }, ...options.value])
const several = computed({
  get: () => [model.value ?? []].flat(),
  set: (values) => { model.value = values.length ? values : undefined },
})
const one = computed({
  get: () => several.value[0] ?? null,
  set: (value) => { model.value = value || undefined },
})
const variant = computed(() => (several.value.length ? 'subtle' : 'outline'))

const people = computed(() => props.filter.person ?? props.filter.icon === 'lucide-user')
const isPerson = (name: string) => people.value && !!name && !/^(unassigned|nobody|none|me|no .*)$/i.test(name)
const face = computed(() => (several.value.length === 1 && isPerson(several.value[0]) ? several.value[0] : undefined))
</script>

<template>
  <MultiSelect v-if="filter.multiple" v-model="several" :options="options" :placeholder="filter.label" :variant="variant">
    <template #prefix><Mark v-if="face" :person="face" size="sm" class="!size-4" /><span v-else-if="filter.icon" :class="filter.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" /></template>
    <template v-if="people" #item-prefix="{ item }"><Mark v-if="isPerson(String(item.value))" :person="item.label" size="sm" class="!size-4" /></template>
  </MultiSelect>
  <component
    :is="options.length > LONG ? Combobox : Select" v-else v-model="one" :options="withAny" :placeholder="filter.label" :variant="variant"
    v-bind="options.length > LONG ? { trigger: 'button' } : { side: 'bottom' }"
  >
    <template v-if="filter.icon" #prefix><span :class="filter.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" /></template>
    <template v-if="people" #item-prefix="{ item }"><Mark v-if="isPerson(String(item.value))" :person="item.label" size="sm" class="!size-4" /><span v-else :class="item.value ? 'lucide-circle-dashed' : 'lucide-users'" class="size-4 text-ink-gray-5" aria-hidden="true" /></template>
  </component>
</template>
