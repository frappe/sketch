<script setup lang="ts">
// A board card: always the same three lines, so every card is one height. Mark and name, one fact, then owner and date.
import { RouterLink } from 'vue-router'
import Facts from './Facts.vue'
import Mark from './Mark.vue'
defineProps<{ title: string; sub?: string; person?: string; company?: string; icon?: string; to?: string; fact?: string; owner?: string; date?: string; late?: boolean; facts?: { icon: string; label: string; person?: boolean }[] }>()
</script>

<template>
  <component :is="to ? RouterLink : 'div'" :to="to" class="block rounded-6 border border-outline-gray-2 bg-surface-elevation-1 p-3 transition-shadow hover:shadow-sm">
    <div class="flex items-center gap-2.5">
      <Mark :person="person" :company="company" :icon="icon" size="lg" />
      <div class="min-w-0 flex-1">
        <div class="truncate text-base-medium text-ink-gray-9">{{ title }}</div>
        <div v-if="sub" class="mt-1 truncate text-sm text-ink-gray-6">{{ sub }}</div>
      </div>
    </div>
    <!-- With `facts` the card is a contact card: the name, a hairline, then one fact a line. -->
    <Facts v-if="facts?.length" :items="facts" class="-mx-3 mt-3 border-t border-outline-gray-1 px-3 pt-3" />
    <div v-if="$slots.fact || fact || date || owner" class="mt-3 flex h-5 items-center gap-2 text-sm text-ink-gray-7">
      <slot name="fact"><span class="truncate text-base-medium tabular-nums text-ink-gray-9">{{ fact }}</span></slot>
      <span class="ms-auto flex shrink-0 items-center gap-2">
        <span v-if="date" class="tabular-nums" :class="late ? 'text-ink-red-6' : 'text-ink-gray-5'">{{ date }}</span>
        <Mark v-if="owner" :person="owner" size="sm" />
      </span>
    </div>
  </component>
</template>
