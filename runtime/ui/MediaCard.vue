<script setup lang="ts">
// A card for things people know by sight: plants, dishes, homes, courses. Its top is a gray tile with an icon, or the user's
// own picture. With `v-model:image` the tile has a button to add one, and to change it later.
// Facts never go in the tile: they belong to the lines under it. Titles hold two lines and footers sit on one
// line across a row of cards.
import { computed, getCurrentInstance, ref } from 'vue'
import { Badge, Button } from 'frappe-ui'
import { RouterLink } from 'vue-router'
import { photo } from 'sketch:people'
import { keepClick } from './clicks'
import Mark from './Mark.vue'
import People from './People.vue'
import { useSurface } from './surfaces'
const props = defineProps<{
  title: string; to?: string; person?: string; icon?: string; badge?: string; label?: string; text?: string
  people?: string[]; meta?: { icon?: string; label: string }[]; end?: string
}>()
const image = defineModel<string>('image')
// Only an app whose records are the user's own asks for their pictures.
const own = !!getCurrentInstance()?.vnode.props?.['onUpdate:image']
const picker = ref<HTMLInputElement>()
function add(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) image.value = URL.createObjectURL(file)
}
const { drawn, card, hover } = useSurface()
// A stock face is a small square photo: blown up to a cover it crops badly, so it sits as a round portrait.
const face = computed(() => (props.person ? photo(props.person) : image.value && /face-\d+\.png/.test(image.value) ? image.value : undefined))
</script>

<template>
  <component :is="to ? RouterLink : 'article'" :to="to" :data-ground="drawn" class="flex h-full min-w-0 flex-col rounded-6 p-1.5 transition-colors" :class="[card, to && hover]">
    <div class="group/tile relative flex overflow-hidden rounded-3" :class="[(face || !image) && 'items-center justify-center bg-surface-gray-2 text-ink-gray-7', !face && image ? 'aspect-video' : !face && own ? 'h-28 sm:aspect-video sm:h-auto' : 'h-28']" @click="keepClick">
      <Mark v-if="face" :person="person ?? title" :image="face" size="2xl" class="!size-20" />
      <img v-else-if="image" :src="image" alt="" class="absolute inset-0 size-full object-cover" />
      <slot v-else name="cover">
        <span :class="icon ?? 'lucide-image'" class="absolute start-3.5 top-3.5 size-6" aria-hidden="true" />
      </slot>
      <Badge v-if="badge" variant="ghost" size="lg" class="absolute end-2 top-2 max-w-[calc(100%-1rem)] bg-surface-base"><span class="min-w-0 truncate">{{ badge }}</span></Badge>
      <template v-if="own && !face">
        <Button
          icon="lucide-camera" :label="image ? `Change the photo of ${title}` : `Add a photo of ${title}`" :tooltip="image ? 'Change photo' : 'Add photo'"
          class="!absolute bottom-2 end-2 !bg-surface-base" :class="image && 'transition-opacity group-focus-within/tile:opacity-100 group-hover/tile:opacity-100 [@media(hover:hover)]:opacity-0'" @click.stop.prevent="picker?.click()"
        />
        <input ref="picker" type="file" accept="image/*" class="hidden" @click.stop @change="add" />
      </template>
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
        <span class="shrink-0" :class="meta?.length && 'ms-auto'" @click="keepClick"><slot name="end"><span class="text-base-medium tabular-nums text-ink-gray-9">{{ end }}</span></slot></span>
      </div>
    </div>
  </component>
</template>
