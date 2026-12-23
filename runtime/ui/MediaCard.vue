<script setup lang="ts">
// A card for browsing: classes, courses, rooms, dishes. Its top is a soft tile with an icon, or with the one fact people
// scan for (`figure`: a time, a date, a level), or the user's own picture. Titles hold two lines and footers sit on one
// line across a row of cards.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { photo } from 'sketch:people'
import Mark from './Mark.vue'
import People from './People.vue'
import { SOFT, type Tone } from './tones'
const props = withDefaults(defineProps<{
  title: string; to?: string; image?: string; person?: string; icon?: string; tone?: Tone; figure?: string; figureNote?: string; badge?: string; label?: string; text?: string
  people?: string[]; meta?: { icon?: string; label: string }[]; end?: string
}>(), { tone: 'gray' })
// A stock face is a small square photo: blown up to a cover it crops badly, so it sits as a round portrait.
const face = computed(() => (props.person ? photo(props.person) : props.image && /face-\d+\.png/.test(props.image) ? props.image : undefined))
</script>

<template>
  <component :is="to ? RouterLink : 'article'" :to="to" class="group flex h-full min-w-0 flex-col rounded-6 border border-outline-gray-2 bg-surface-base p-1.5 transition-colors hover:border-outline-gray-3">
    <div class="relative flex overflow-hidden rounded-[7px]" :class="[face || !image ? SOFT[tone] : 'aspect-[16/9]', face ? 'h-36 items-center justify-center' : !image && 'h-28 items-end justify-between p-3.5']">
      <Mark v-if="face" :person="person ?? title" :image="face" size="2xl" class="!size-20" />
      <img v-else-if="image" :src="image" alt="" class="absolute inset-0 size-full object-cover" />
      <slot v-else name="cover">
        <span v-if="figure" class="min-w-0"><span class="block truncate text-3xl-semibold tabular-nums">{{ figure }}</span><span v-if="figureNote" class="mt-1.5 block truncate text-sm">{{ figureNote }}</span></span>
        <span :class="[icon ?? 'lucide-image', figure ? 'size-5 self-start' : 'size-7']" class="shrink-0" aria-hidden="true" />
      </slot>
      <span v-if="badge" class="absolute end-2 top-2 rounded-full bg-surface-base px-2 py-1 text-sm-medium text-ink-gray-8 shadow-sm">{{ badge }}</span>
    </div>
    <div class="flex flex-1 flex-col px-2.5 pt-3 pb-2">
      <div v-if="label || people?.length" class="flex h-6 items-center justify-between gap-2">
        <span class="truncate text-sm text-ink-gray-6">{{ label }}</span>
        <People v-if="people?.length" :names="people" />
      </div>
      <h3 class="mt-1 line-clamp-2 text-lg-semibold text-ink-gray-9">{{ title }}</h3>
      <p v-if="text" class="mt-1.5 line-clamp-2 text-p-sm text-ink-gray-6">{{ text }}</p>
      <div class="mt-auto flex items-center gap-3 pt-4 text-sm text-ink-gray-6">
        <span v-for="m in meta" :key="m.label" class="flex min-w-0 items-center gap-1.5"><span v-if="m.icon" :class="m.icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" /><span class="truncate">{{ m.label }}</span></span>
        <span class="ms-auto shrink-0"><slot name="end"><span class="text-base-medium tabular-nums text-ink-gray-9">{{ end }}</span></slot></span>
      </div>
    </div>
  </component>
</template>
