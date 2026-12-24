<script setup lang="ts">
// A card for a thing people know by name rather than by picture: a job, a project, a branch, a plan, a report.
// Mark and status on top, name and one line, then facts on one line at the foot, level across a row of cards.
// Other looks of the same facts: `figure` leads with the number, `side` puts the mark beside the text.
import { Progress } from 'frappe-ui'
import { RouterLink } from 'vue-router'
import Facts from './Facts.vue'
import Mark from './Mark.vue'
import People from './People.vue'
import Status from './Status.vue'
import { useSurface, type Surface } from './surfaces'
import type { Tone } from './tones'
const props = withDefaults(defineProps<{
  title: string; text?: string; to?: string; person?: string; company?: string; icon?: string; image?: string; tone?: Tone
  status?: string; statusTone?: Tone; value?: string; note?: string; progress?: number; people?: string[]; meta?: { icon?: string; label: string }[]
  /** One under another instead of on one line, for a card that is read rather than scanned. */
  facts?: { icon: string; label: string; person?: boolean }[]
  look?: 'mark' | 'figure' | 'side'
  /** With `side`: words in place of the mark, like a time (['7:00', 'AM']) or a date (['24', 'Dec']). */
  lead?: [string, string?]
  surface?: Surface
}>(), { look: 'mark', surface: 'outline' })
const { drawn, card, hover } = useSurface(() => props.surface)
</script>

<template>
  <component :is="to ? RouterLink : 'article'" :to="to" :data-ground="drawn" class="flex h-full min-w-0 flex-col rounded-6 p-4 transition-colors" :class="[card, to && hover]">
    <div class="flex justify-between gap-3" :class="look === 'mark' ? 'items-start' : 'items-center'">
      <div v-if="look === 'side' && lead" class="w-16 shrink-0 self-stretch border-e border-outline-gray-1 pe-3 text-end"><p class="text-lg-semibold tabular-nums text-ink-gray-9">{{ lead[0] }}</p><p v-if="lead[1]" class="mt-1 text-sm text-ink-gray-5">{{ lead[1] }}</p></div>
      <Mark v-else :person="person" :company="company" :icon="icon" :image="image" :tone="tone" :size="look === 'figure' ? 'md' : 'xl'" />
      <div v-if="look !== 'mark'" class="min-w-0 flex-1">
        <h3 class="truncate text-ink-gray-9" :class="look === 'figure' ? 'text-base-medium' : 'text-lg-semibold'">{{ title }}</h3>
        <p v-if="look === 'side' && text" class="mt-1 truncate text-base text-ink-gray-6">{{ text }}</p>
      </div>
      <div class="flex shrink-0 items-center gap-2"><slot name="end"><Status v-if="status" :label="status" :tone="statusTone" class="!text-sm" /></slot></div>
    </div>
    <template v-if="look === 'mark'">
      <h3 class="mt-4 line-clamp-2 text-lg-semibold text-ink-gray-9">{{ title }}</h3>
      <p v-if="text" class="mt-1.5 line-clamp-2 text-p-sm text-ink-gray-6">{{ text }}</p>
    </template>
    <div v-if="value" class="mt-4 flex items-baseline justify-between gap-3"><span class="tabular-nums text-ink-gray-9" :class="look === 'figure' ? 'text-3xl-semibold' : 'text-2xl-semibold'">{{ value }}</span><span v-if="note" class="truncate text-sm tabular-nums text-ink-gray-6">{{ note }}</span></div>
    <p v-if="look === 'figure' && text" class="mt-2 line-clamp-2 text-p-sm text-ink-gray-6">{{ text }}</p>
    <Facts v-if="facts?.length" :items="facts" class="mt-4" />
    <slot />
    <div v-if="progress !== undefined || meta?.length || people?.length || $slots.action" class="mt-auto pt-4">
      <Progress v-if="progress !== undefined" :value="progress" size="md" class="[&:not(:last-child)]:mb-3" />
      <div v-if="meta?.length || people?.length" class="flex min-h-6 flex-wrap items-center gap-x-3 gap-y-2 text-sm text-ink-gray-6">
        <span v-for="m in meta" :key="m.label" class="flex max-w-full items-center gap-1.5"><span v-if="m.icon" :class="m.icon" class="size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" /><span class="truncate">{{ m.label }}</span></span>
        <People v-if="people?.length" :names="people" class="ms-auto" />
      </div>
      <!-- A button for the card, the full width of it: Book, Buy, Renew. -->
      <div v-if="$slots.action" class="grid [&:not(:first-child)]:mt-4" @click.prevent.stop><slot name="action" /></div>
    </div>
  </component>
</template>
