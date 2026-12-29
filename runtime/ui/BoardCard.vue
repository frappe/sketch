<script setup lang="ts">
// A board card as frappe-ui's Kanban draws it: a head with the face or logo, the name and a figure, a hairline, then one
// short fact a line, each with its icon. The slot holds an Inset: what happens next, or what holds it up.
import { computed, inject, useSlots, watchEffect } from 'vue'
import { RouterLink } from 'vue-router'
import Facts from './Facts.vue'
import Mark from './Mark.vue'
import { BOARD_LINK, tellGround } from './surfaces'
type Fact = { icon?: string; label: string; person?: boolean; late?: boolean }
const props = defineProps<{ title: string; sub?: string; person?: string; company?: string; icon?: string; to?: string; fact?: string; owner?: string; date?: string; late?: boolean; facts?: Fact[] }>()
const slots = useSlots()
tellGround(computed(() => 'base'))
// `sub`, `date` and `owner` are lines too, and so is a `fact` too long for the head.
const long = computed(() => (props.fact?.length ?? 0) > 12)
const lines = computed<Fact[]>(() => [
  ...(props.sub ? [{ icon: props.sub === props.company ? 'lucide-building-2' : 'lucide-text', label: props.sub }] : []),
  ...(long.value ? [{ icon: 'lucide-info', label: props.fact! }] : []),
  ...(props.facts ?? []),
  ...(props.date ? [{ icon: 'lucide-calendar', label: props.date, late: props.late }] : []),
  ...(props.owner ? [{ icon: 'lucide-user', label: props.owner, person: true }] : []),
])
const inBoard = inject<((to?: string) => void) | undefined>(BOARD_LINK, undefined)
watchEffect(() => inBoard?.(props.to))
</script>

<template>
  <component
    :is="to && !inBoard ? RouterLink : 'div'" :to="inBoard ? undefined : to" data-ground="base"
    class="block rounded-6 bg-surface-elevation-1 shadow-[0_1px_3px_rgba(0,0,0,0.14),0_0_1px_rgba(0,0,0,0.14)] dark:bg-surface-elevation-2 dark:shadow-sm"
  >
    <div class="flex h-11 items-center gap-2 px-3.5" :class="(lines.length || slots.default) && 'border-b border-outline-gray-1 dark:border-outline-gray-2'">
      <Mark v-if="person || company || icon" :person="person" :company="company" :icon="icon" size="sm" class="shrink-0" />
      <span class="min-w-0 flex-1 truncate text-base-medium text-ink-gray-8" :title="title">{{ title }}</span>
      <span v-if="$slots.fact || (fact && !long)" class="flex shrink-0 items-center gap-1.5 text-base tabular-nums text-ink-gray-7"><slot name="fact">{{ fact }}</slot></span>
    </div>
    <Facts v-if="lines.length" :items="lines" class="px-4 pb-3.5 pt-3 !text-ink-gray-6 [&>li+li]:!mt-3.5" />
    <div v-if="$slots.default" class="px-2.5 pb-2.5 [&>:not([data-ground])]:px-1.5" :class="lines.length ? '-mt-0.5' : 'pt-3'"><slot /></div>
  </component>
</template>
