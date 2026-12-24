<script setup lang="ts">
// A board card: white with a soft shadow and no border, on a gray column or on the page. Short, it is always the same
// three lines: mark and name, one fact, then owner and date. With `facts` it is the card of the Frappe CRM board, as
// frappe-ui's Kanban draws it: a head with the logo, the name and a figure, a hairline, then one fact a line. The slot
// holds an Inset: what happens next, or what holds it up. A long name takes a second line: a cut one cannot be told apart.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { day } from './formats'
import Facts from './Facts.vue'
import Mark from './Mark.vue'
import { tellGround } from './surfaces'
defineProps<{ title: string; sub?: string; person?: string; company?: string; icon?: string; to?: string; fact?: string; owner?: string; date?: string; late?: boolean; facts?: { icon?: string; label: string; person?: boolean; late?: boolean }[] }>()
tellGround(computed(() => 'base'))
</script>

<template>
  <component
    :is="to ? RouterLink : 'div'" :to="to" data-ground="base"
    class="block rounded-6 bg-surface-elevation-1 shadow-[0_1px_3px_rgba(0,0,0,0.14),0_0_1px_rgba(0,0,0,0.14)] transition-shadow hover:shadow dark:bg-surface-elevation-2 dark:shadow-sm" :class="facts?.length ? 'pb-3.5' : 'p-3'"
  >
    <template v-if="facts?.length">
      <div class="flex min-h-11 items-center gap-2 border-b py-2 border-outline-gray-1 px-3.5 dark:border-outline-gray-2">
        <Mark v-if="person || company || icon" :person="person" :company="company" :icon="icon" size="sm" />
        <span class="line-clamp-2 min-w-0 flex-1 text-base-medium !leading-[1.35] text-ink-gray-8">{{ title }}</span>
        <slot name="fact"><span v-if="fact" class="shrink-0 text-base tabular-nums text-ink-gray-7">{{ fact }}</span></slot>
      </div>
      <Facts :items="facts" class="px-4 pt-3" />
      <div v-if="$slots.default" class="px-2.5 pt-3 -mb-1"><slot /></div>
    </template>
    <template v-else>
      <div class="flex items-center gap-2.5">
        <Mark :person="person" :company="company" :icon="icon" size="lg" />
        <div class="min-w-0 flex-1">
          <div class="line-clamp-2 text-base-medium !leading-[1.35] text-ink-gray-9">{{ title }}</div>
          <div v-if="sub" class="mt-0.5 truncate text-sm text-ink-gray-6">{{ sub }}</div>
        </div>
      </div>
      <div v-if="$slots.fact || fact || date || owner" class="mt-3 flex h-5 items-center gap-2 text-sm text-ink-gray-7">
        <slot name="fact"><span class="truncate text-base-medium tabular-nums text-ink-gray-9">{{ fact }}</span></slot>
        <span class="ms-auto flex shrink-0 items-center gap-2">
          <span v-if="date" class="tabular-nums" :class="late ? 'text-ink-red-6' : 'text-ink-gray-5'">{{ day(date) }}</span>
          <Mark v-if="owner" :person="owner" size="sm" />
        </span>
      </div>
      <div v-if="$slots.default" class="mt-3 -mx-1 -mb-1"><slot /></div>
    </template>
  </component>
</template>
