<script setup lang="ts">
// A pen line under a word, or a loop around a number.
withDefaults(defineProps<{ as?: 'underline' | 'circle' }>(), { as: 'underline' })
</script>

<template>
  <span class="relative inline-block max-w-full" :class="as === 'circle' && 'whitespace-nowrap'"
    ><slot /><svg
      class="pointer-events-none absolute overflow-visible text-ink-red-4"
      :class="as === 'circle' ? '-inset-x-3 -inset-y-1.5 h-[calc(100%+12px)] w-[calc(100%+24px)]' : 'inset-x-0 -bottom-1 h-1.5 w-full'"
      :viewBox="as === 'circle' ? '0 0 100 50' : '0 0 100 6'"
      preserveAspectRatio="none"
      fill="none"
      stroke="currentColor"
      stroke-width="1.8"
      stroke-linecap="round"
      aria-hidden="true"
    >
      <path
        v-if="as === 'circle'"
        vector-effect="non-scaling-stroke"
        d="M62 4C38 -1 6 5 2.500 24C-0.500 42 30 49.500 55 48C82 46.500 99 37 97.500 22C96 7 68 1 44 4.500"
      />
      <path v-else vector-effect="non-scaling-stroke" d="M1 3.800C22 1.400 48 1.200 99 2.600C74 3 52 3.900 36 5.400" />
    </svg></span>
</template>
