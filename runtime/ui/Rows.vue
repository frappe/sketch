<script setup lang="ts" generic="T">
// Rows of things to read or act on, inside a Panel (`flush`) or on the page. Each row is a <Row>.
// `group-by` puts them under quiet headings (Late, Today, Next): one list that says it all, where three cards would not.
// On the page a line parts the rows, and starts where their text does. Inside a card or the side column, which have lines of their own, space does it.
import { computed, inject, provide, type ComputedRef } from 'vue'
import { List } from 'frappe-ui/list'
import Dot from './Dot.vue'
import { BLED, IN_ROWS, useGround } from './surfaces'
import type { Tone } from './tones'
type Group = { value: any; label?: string; note?: string; tone?: Tone }
const props = defineProps<{ items: T[]; compact?: boolean; groupBy?: string; groups?: Group[] }>()
const ground = useGround()
const bled = inject<ComputedRef<boolean> | undefined>(BLED, undefined)
provide(IN_ROWS, true)
const of = (item: T) => (item as any)[props.groupBy!]
// Without `groups`, each value heads its own rows, in the order they come.
const bands = computed<(Group & { items: T[] })[]>(() => props.groupBy
  ? (props.groups ?? [...new Set(props.items.map(of))].map((value) => ({ value }) as Group))
      .map((g) => ({ ...g, label: g.label ?? String(g.value), items: props.items.filter((i) => of(i) === g.value) })).filter((g) => g.items.length)
  : [{ value: null, items: props.items }])
</script>

<template>
  <div data-rows :class="!ground && ['text-start', !bled && '-mx-3 !w-[calc(100%+1.5rem)]']">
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
