<script setup lang="ts">
// A card for browsing: classes, courses, rooms, dishes. Its top is a soft tile with an icon, or the user's own picture.
// Facts never go in the tile: they belong to the lines under it. Titles hold two lines and footers sit on one
// line across a row of cards.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { photo } from 'sketch:people'
import Mark from './Mark.vue'
import People from './People.vue'
import { useSurface, type Surface } from './surfaces'
import { SOFT, type Tone } from './tones'
const props = withDefaults(defineProps<{
  title: string; to?: string; image?: string; person?: string; icon?: string; tone?: Tone; badge?: string; label?: string; text?: string
  people?: string[]; meta?: { icon?: string; label: string }[]; end?: string; surface?: Surface
}>(), { tone: 'gray', surface: 'outline' })
const { drawn, card, hover } = useSurface(() => props.surface)
// A stock face is a small square photo: blown up to a cover it crops badly, so it sits as a round portrait.
const face = computed(() => (props.person ? photo(props.person) : props.image && /face-\d+\.png/.test(props.image) ? props.image : undefined))
</script>

<template>
  <component :is="to ? RouterLink : 'article'" :to="to" :data-ground="drawn" class="group flex h-full min-w-0 flex-col rounded-6 p-1.5 transition-colors" :class="[card, hover]">
    <div class="relative flex overflow-hidden rounded-[7px]" :class="[face || !image ? SOFT[tone] : 'aspect-[16/9]', face ? 'h-28 items-center justify-center' : !image && 'h-28 items-center justify-center']">
      <Mark v-if="face" :person="person ?? title" :image="face" size="2xl" class="!size-20" />
      <img v-else-if="image" :src="image" alt="" class="absolute inset-0 size-full object-cover" />
      <slot v-else name="cover">
        <span :class="icon ?? 'lucide-image'" class="absolute -bottom-7 -end-3 size-32 -rotate-12 opacity-[0.13] transition-transform duration-300 group-hover:-rotate-6 group-hover:scale-105" aria-hidden="true" />
        <span :class="icon ?? 'lucide-image'" class="absolute start-3.5 top-3.5 size-6" aria-hidden="true" />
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
      <div class="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-4 text-sm text-ink-gray-6">
        <span v-for="m in meta" :key="m.label" class="flex max-w-full items-center gap-1.5"><span v-if="m.icon" :class="m.icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" /><span class="truncate">{{ m.label }}</span></span>
        <span class="ms-auto shrink-0"><slot name="end"><span class="text-base-medium tabular-nums text-ink-gray-9">{{ end }}</span></slot></span>
      </div>
    </div>
  </component>
</template>
