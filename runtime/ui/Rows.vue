<script setup lang="ts" generic="T">
// Rows of things to read or act on, inside a Panel (`flush`) or on the page. Each row is a <Row>.
// `group-by` puts them under quiet headings (Late, Today, Next): one list that says it all, where three cards would not.
// On the page a line parts the rows, and starts where their text does. Inside a card or the side column, which have lines of their own, space does it.
import { computed, provide } from 'vue'
import { List } from 'frappe-ui/list'
import Dot from './Dot.vue'
import { intoGroups } from './groups'
import { IN_ROWS, useGround, useGutter } from './surfaces'
import type { Tone } from './tones'
type Group = { value: any; label?: string; note?: string; tone?: Tone }
const props = defineProps<{ items: T[]; compact?: boolean; groupBy?: string; groups?: Group[] }>()
const ground = useGround()
const gutter = useGutter()
// In a padded Panel only rows that stand right in it run into the padding. In a box of your own they keep to the box.
const margin = computed(() => (ground?.value ? gutter?.value === 'padded' && '[[data-panel-body]>&]:-mx-3' : gutter?.value !== 'bled' && '-mx-3 !w-[calc(100%+1.5rem)]'))
provide(IN_ROWS, true)
// Without `groups`, each value heads its own rows, in the order they come.
const bands = computed<(Group & { items: T[] })[]>(() => props.groupBy
  ? intoGroups(props.items, props.groups ?? [], (item: any) => item[props.groupBy!])
  : [{ value: null, items: props.items }])
</script>

<template>
  <div data-rows :class="[!ground && 'text-start', margin]">
    <section v-for="g in bands" :key="String(g.value)" class="[&+&]:mt-7">
      <h3 v-if="groupBy" :data-label="g.label" class="mb-1 flex h-7 items-center gap-2 px-3 text-base-medium text-ink-gray-9">
        <Dot v-if="g.tone" :tone="g.tone" />{{ g.label }}<span class="font-normal tabular-nums text-ink-gray-5">{{ g.items.length }}</span>
        <span v-if="g.note" class="ms-auto font-normal tabular-nums text-ink-gray-6">{{ g.note }}</span>
      </h3>
      <List :divider="ground ? 'none' : 'inset'" class="list-gap-3 list-row-px-3" :row-height="compact ? 44 : 56">
        <template v-for="(item, index) in g.items" :key="(item as any)?.id ?? index"><slot :item="item" :index="index" /></template>
      </List>
    </section>
  </div>
</template>
