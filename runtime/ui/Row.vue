<script setup lang="ts">
// One row: a face, logo or icon, a title with one line under it, and one thing at the end (#end). `lead` puts a time or
// a date first, in place of the mark. `v-model:done` puts a checkbox first, for a list to tick off.
import { computed, getCurrentInstance, inject, type FunctionalComponent } from 'vue'
import { Checkbox } from 'frappe-ui'
import { List, ListCell, ListRow } from 'frappe-ui/list'
import { keepClick } from './clicks'
import Mark from './Mark.vue'
import { IN_ROWS, useGutter } from './surfaces'
import type { Tone } from './tones'
const props = defineProps<{ title: string; sub?: string; to?: string; person?: string; company?: string; icon?: string; image?: string; tone?: Tone; strong?: boolean; lead?: [string, string?]; onClick?: () => void }>()
const done = defineModel<boolean | undefined>('done', { default: undefined })
// A bound record that has no `done` yet is one to tick off too.
const ticks = !!getCurrentInstance()?.vnode.props?.['onUpdate:done']
// "7:00" and "PM" are one time: the second line is for how long it takes.
const first = computed(() => (/^[ap]\.?m\.?$/i.test(props.lead?.[1] ?? '') ? [props.lead!.join(' ')] : props.lead))
const inRows = inject(IN_ROWS, false)
const gutter = useGutter()
const Bare: FunctionalComponent = (_, { slots }) => slots.default?.()
</script>

<template>
  <component :is="inRows ? Bare : List" v-bind="inRows ? {} : { divider: 'none', rowHeight: 56, class: ['list-gap-3 list-row-px-3', gutter !== 'flush' && '-mx-3'] }">
  <ListRow v-bind="{ ...(to ? { route: to } : {}), ...(onClick ? { onClick } : {}) }">
    <ListCell @click="keepClick">
      <label v-if="ticks || done !== undefined" class="-m-2 grid cursor-pointer place-items-center p-2" :class="(person || company || icon || image || lead) && 'me-1'"><Checkbox :model-value="!!done" size="md" :aria-label="title" @update:model-value="done = !!$event" /></label>
      <slot name="mark"><div v-if="first" class="w-18 whitespace-nowrap"><div class="text-base-medium tabular-nums text-ink-gray-9">{{ first[0] }}</div><div v-if="first[1]" class="mt-1 text-sm text-ink-gray-6">{{ first[1] }}</div></div><Mark v-else-if="person || company || icon || image" :person="person" :company="company" :icon="icon" :image="image" :tone="tone" size="lg" /></slot>
    </ListCell>
    <ListCell>
      <div class="min-w-0 flex-1">
        <div class="truncate" :class="done ? 'text-base text-ink-gray-5 line-through' : strong === false ? 'text-base text-ink-gray-8' : 'text-base-medium text-ink-gray-9'">{{ title }}</div>
        <div v-if="sub" class="mt-1 truncate text-sm text-ink-gray-6">{{ sub }}</div>
      </div>
    </ListCell>
    <!-- A closing Status takes one width, so the dots and the figures before them line up from row to row. -->
    <ListCell @click="keepClick"><div class="flex items-center justify-end gap-4 text-base tabular-nums text-ink-gray-7 [&>[data-status]:last-child]:min-w-23"><slot name="end" /></div></ListCell>
  </ListRow>
  </component>
</template>
