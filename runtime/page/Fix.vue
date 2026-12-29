<script setup lang="ts">
import Heading from './Heading.vue'
import Shot, { type Part } from './Shot.vue'

// One fix, shown and not told: the part of the screenshot as it is, and beside it the same part drawn anew, live, from
// frappe-ui in the slot. Under each other on a phone.
defineProps<{ title: string; now: { src: string; alt: string; crop?: Part; screen?: number } }>()
</script>

<template>
  <div>
    <Heading :level="3" class="text-center">{{ title }}</Heading>
    <div class="mt-4 flex flex-col gap-5 md:flex-row md:justify-center">
      <div class="min-w-0">
        <p class="page-pen mb-2 w-fit -rotate-[5deg] text-5xl text-ink-red-6">now</p>
        <Shot v-bind="now" actual />
      </div>
      <svg class="shrink-0 text-ink-gray-6 max-md:mx-auto max-md:rotate-90 md:mt-12" width="44" height="28" viewBox="0 0 40 28" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 13.5C11 20 23 21 36 13.2" />
        <path d="M27.6 9.4C30.6 11 33.4 12.2 36.4 13C34.6 15.6 33.2 18.4 32.4 21.4" />
      </svg>
      <div class="min-w-0">
        <p class="page-pen mb-2 w-fit -rotate-[5deg] text-5xl text-ink-green-6">instead</p>
        <div class="min-w-[240px] rounded-5 border border-outline-gray-2 bg-surface-base p-5 md:w-fit md:max-w-full"><slot /></div>
      </div>
    </div>
  </div>
</template>
