<script setup lang="ts">
import { computed } from 'vue'

// A few words in pen beside a picture, with an arrow to the thing they are about. It takes its own space in the layout,
// so it never covers anything, and it wraps before it runs past an edge. `points` is where the arrow goes, `flip` puts
// it before the words.
const props = withDefaults(defineProps<{ points?: 'down' | 'up' | 'left' | 'right'; flip?: boolean }>(), { points: 'down' })
const level = computed(() => props.points === 'left' || props.points === 'right')
const first = computed(() => props.points === 'left' || props.flip)
// Beside more than one line, an arrow stays at the end that is next to the thing.
const end = { down: 'self-end', up: 'self-start', left: '', right: '' }
// One drawing turned over: across for an arrow before the words, down for one that points up.
const turn = computed(() => `scale(${first.value ? -1 : 1}, ${props.points === 'up' ? -1 : 1})`)
</script>

<template>
  <div class="page-pen flex w-fit max-w-[min(280px,100%)] items-center gap-1.5 text-3xl text-ink-gray-8" :class="first && 'flex-row-reverse'">
    <span class="min-w-0 text-balance break-words"><slot /></span>
    <svg class="shrink-0" :class="end[points]" :style="{ transform: turn }" width="40" height="34" viewBox="0 0 40 34" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <template v-if="level">
        <path d="M3 13.5C11 21.5 23 23.2 36 15.2" />
        <path d="M27.6 12.4C30.6 13.6 33.4 14.4 36.4 15C34.6 17.6 33.2 20.4 32.4 23.4" />
      </template>
      <template v-else>
        <path d="M3 5.2C15 2.6 27.4 9 28.6 30.2" />
        <path d="M21.4 23.6C23.8 25.6 26.4 28 28.7 30.8C30.4 27.6 32.6 24.6 35.4 22.2" />
      </template>
    </svg>
  </div>
</template>
