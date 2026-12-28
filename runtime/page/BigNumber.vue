<script setup lang="ts">
import { computed } from 'vue'
import { RED } from './colours'
import HandMark from './HandMark.vue'
import Rich from './Rich.vue'

// The one number the page is about, large. With `of`, every item is a square and the counted ones are red.
const props = defineProps<{ value: string | number; text: string; count?: number; of?: number; circle?: boolean }>()

// More squares than a person can take in say nothing, and a thousand fill three screens. Past 200 one square is 1%.
const share = computed(() => (props.of ?? 0) > 200)
const squares = computed(() => (share.value ? 100 : (props.of ?? 0)))
const red = computed(() => {
  const count = props.count ?? 0
  if (!share.value || count <= 0 || count >= props.of!) return count
  return Math.min(99, Math.max(1, Math.round((count / props.of!) * 100)))
})
// A long number stays inside a phone.
const size = computed(() => (String(props.value).length > 7 ? 'text-9xl-semibold sm:text-12xl-semibold' : 'text-12xl-semibold'))
</script>

<template>
  <div class="rounded-5 bg-surface-gray-1 p-5" :class="squares && 'grid grid-cols-1 items-center gap-x-8 gap-y-5 sm:grid-cols-[minmax(200px,auto)_minmax(0,1fr)]'">
    <div>
      <p class="tabular-nums text-ink-gray-9" :class="size"><HandMark v-if="circle" as="circle">{{ value }}</HandMark><template v-else>{{ value }}</template></p>
      <!-- No width of its own, so the number alone sets the column. -->
      <p class="mt-2 w-0 min-w-full text-p-base text-ink-gray-7"><Rich :text="text" /></p>
    </div>
    <div v-if="squares">
      <div class="grid grid-cols-[repeat(auto-fill,minmax(18px,1fr))] gap-1" aria-hidden="true">
        <span v-for="n in squares" :key="n" class="aspect-square rounded-1" :class="n <= red ? RED : 'border border-outline-gray-3'" />
      </div>
      <p v-if="share" class="mt-2 text-p-sm text-ink-gray-6">One square is 1%.</p>
    </div>
  </div>
</template>
