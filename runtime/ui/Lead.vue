<script setup lang="ts">
// The one thing a small app's page is about right now, over the list it comes from: the next stop, the dose due, how far
// the packing is. Large words, two or three facts or a Dial beside them, and its buttons under it. A plain fill over a list,
// and outlined like its neighbours on an overview.
import { Progress } from 'frappe-ui'
import Dot from './Dot.vue'
import Mark from './Mark.vue'
import { useLeadSurface } from './surfaces'
import type { Tone } from './tones'
defineProps<{
  title: string; label?: string; sub?: string; tone?: Tone
  person?: string; company?: string; icon?: string; image?: string
  facts?: { label: string; value: string | number }[]
  /** A bar along its foot, 0 to 100, with what it counts: "3 of 12 delivered". */
  progress?: { value: number; label: string }
}>()
const { drawn, card } = useLeadSurface()
</script>

<template>
  <section data-lead :data-values="facts?.map((f) => f.value).join('|')" :data-ground="drawn" class="min-w-0 rounded-7 p-5" :class="card">
    <div class="flex flex-wrap items-center gap-x-8 gap-y-5">
      <div class="flex min-w-0 flex-1 basis-64 items-center gap-4">
        <Mark v-if="person || company || icon || image" :person="person" :company="company" :icon="icon" :image="image" :tone="tone" size="2xl" />
        <div class="min-w-0">
          <p v-if="label" class="mb-1.5 flex items-center gap-1.5 text-base text-ink-gray-6"><Dot v-if="tone" :tone="tone" />{{ label }}</p>
          <h2 class="text-2xl-semibold tabular-nums text-ink-gray-9">{{ title }}</h2>
          <p v-if="sub" class="mt-1.5 text-p-base text-ink-gray-6">{{ sub }}</p>
        </div>
      </div>
      <!-- A Dial takes the end, and the facts then sit under the words. -->
      <dl v-if="facts?.length" class="flex shrink-0 flex-wrap gap-x-7 gap-y-3" :class="$slots.end && 'order-last basis-full'">
        <div v-for="f in facts.slice(0, 3)" :key="f.label" class="flex flex-col"><dt class="text-sm text-ink-gray-5">{{ f.label }}</dt><dd class="mt-1.5 text-lg-semibold tabular-nums text-ink-gray-9">{{ f.value }}</dd></div>
      </dl>
      <slot name="end" />
    </div>
    <div v-if="progress" class="mt-5"><Progress size="lg" :value="progress.value" /><p class="mt-2.5 text-sm tabular-nums text-ink-gray-6">{{ progress.label }}</p></div>
    <slot />
    <div v-if="$slots.actions" class="mt-5 flex flex-wrap items-center gap-2"><slot name="actions" /></div>
  </section>
</template>
