<script setup lang="ts">
// A card for a thing people know by name rather than by picture: a job, a project, a branch, a plan, a report.
// Mark and status on top, name and one line, then facts on one line at the foot, level across a row of cards.
import { Progress } from 'frappe-ui'
import { RouterLink } from 'vue-router'
import Mark from './Mark.vue'
import People from './People.vue'
import Status from './Status.vue'
import type { Tone } from './tones'
defineProps<{
  title: string; text?: string; to?: string; person?: string; company?: string; icon?: string; image?: string; tone?: Tone
  status?: string; statusTone?: Tone; value?: string; note?: string; progress?: number; people?: string[]; meta?: { icon?: string; label: string }[]
}>()
</script>

<template>
  <component :is="to ? RouterLink : 'article'" :to="to" class="flex h-full min-w-0 flex-col rounded-6 border border-outline-gray-2 bg-surface-base p-4 transition-colors" :class="to && 'hover:border-outline-gray-3'">
    <div class="flex items-start justify-between gap-3">
      <Mark :person="person" :company="company" :icon="icon" :image="image" :tone="tone" size="xl" />
      <slot name="end"><Status v-if="status" :label="status" :tone="statusTone" class="!text-sm" /></slot>
    </div>
    <h3 class="mt-4 line-clamp-2 text-lg-semibold text-ink-gray-9">{{ title }}</h3>
    <p v-if="text" class="mt-1.5 line-clamp-2 text-p-sm text-ink-gray-6">{{ text }}</p>
    <div v-if="value" class="mt-4 flex items-baseline justify-between gap-3"><span class="text-2xl-semibold tabular-nums text-ink-gray-9">{{ value }}</span><span v-if="note" class="truncate text-sm tabular-nums text-ink-gray-6">{{ note }}</span></div>
    <slot />
    <div class="mt-auto pt-4">
      <Progress v-if="progress !== undefined" :value="progress" size="md" class="mb-3" />
      <div class="flex h-6 items-center gap-3 text-sm text-ink-gray-6">
        <span v-for="m in meta" :key="m.label" class="flex min-w-0 items-center gap-1.5"><span v-if="m.icon" :class="m.icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" /><span class="truncate">{{ m.label }}</span></span>
        <People v-if="people?.length" :names="people" class="ms-auto" />
      </div>
    </div>
  </component>
</template>
