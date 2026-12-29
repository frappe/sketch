<script setup lang="ts">
/**
 * One list of Settings → Organisation under its heading, with how many there are. The server answers in batches; the
 * button asks for the next. Not as the reader scrolls: the lists sit under each other, and a member list that kept
 * growing would never let them reach Invited.
 */
import { Button } from 'frappe-ui'

/** `everyone` is the count before a search, so a searched list reads "3 of 213". */
defineProps<{
  title: string
  total: number
  shown: number
  everyone?: number
  loading?: boolean
  failed?: boolean
}>()
defineEmits<{ more: [] }>()
</script>

<template>
  <section>
    <h3 class="flex items-baseline gap-1.5 text-base-medium text-ink-gray-8">
      {{ title }}
      <span class="text-p-sm font-normal tabular-nums text-ink-gray-5">
        {{ everyone && everyone !== total ? `${total} of ${everyone}` : total }}
      </span>
    </h3>
    <slot name="search" />
    <ul v-if="shown" :aria-label="title" class="mt-1 divide-y divide-outline-gray-1"><slot /></ul>
    <slot v-else name="empty" />
    <div v-if="shown && shown < total" class="flex items-center gap-2 border-t border-outline-gray-1 pt-3">
      <Button label="Show more" :loading="loading" theme="gray" variant="subtle" @click="$emit('more')" />
      <span class="text-p-sm tabular-nums text-ink-gray-5" role="status">
        {{ failed ? "Couldn't load more. Try again." : `${shown} of ${total}` }}
      </span>
    </div>
  </section>
</template>
