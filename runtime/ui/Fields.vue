<script setup lang="ts">
// A record's properties: an icon and a label on the left, the value on the right, one line each, in titled groups.
import { missing } from './formats'
import Mark from './Mark.vue'
import People from './People.vue'
import Status from './Status.vue'
import Tag from './Tag.vue'
import type { Tone } from './tones'
type Field = { label: string; icon?: string; value: any; type?: 'text' | 'person' | 'people' | 'company' | 'status' | 'tags' | 'link'; tone?: Tone }
defineProps<{ title?: string; items: Field[] }>()
const empty = (value: any) => missing(value) || (Array.isArray(value) && !value.length)
</script>

<template>
  <section class="[&+&]:mt-6 [&+&]:border-t [&+&]:border-outline-gray-1 [&+&]:pt-5">
    <h2 v-if="title" class="mb-2 text-base-semibold text-ink-gray-9">{{ title }}</h2>
    <dl>
      <div v-for="f in items" :key="f.label" class="grid min-h-9 grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-2 text-base">
        <dt class="flex min-w-0 items-center gap-2 text-ink-gray-6"><span v-if="f.icon" :class="f.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" /><span class="truncate">{{ f.label }}</span></dt>
        <dd class="min-w-0 text-ink-gray-8">
          <span v-if="empty(f.value)" class="block truncate text-ink-gray-4">Empty</span>
          <span v-else-if="f.type === 'person' || f.type === 'company'" class="flex items-center gap-2"><Mark :person="f.type === 'person' ? f.value : undefined" :company="f.type === 'company' ? f.value : undefined" size="sm" /><span class="truncate">{{ f.value }}</span></span>
          <People v-else-if="f.type === 'people'" :names="f.value" :max="5" />
          <Status v-else-if="f.type === 'status'" :label="f.value" :tone="f.tone" />
          <span v-else-if="f.type === 'tags'" class="flex flex-wrap gap-1 py-1"><Tag v-for="t in f.value" :key="t" :label="t" /></span>
          <span v-else-if="f.type === 'link'" class="block truncate text-ink-blue-link">{{ f.value }}</span>
          <span v-else class="block truncate">{{ f.value }}</span>
        </dd>
      </div>
    </dl>
  </section>
</template>
