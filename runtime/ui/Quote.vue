<script setup lang="ts">
// The parts of the chat being replied to, one line each: a gray list in the composer, quiet lines over the message once
// it is sent. One on its own may take two lines.
import { Button } from 'frappe-ui'
defineProps<{ quotes: string[]; removable?: boolean }>()
defineEmits<{ remove: [at: number] }>()
</script>

<template>
  <ul class="min-w-0" :class="removable ? 'max-h-[7.25rem] overflow-y-auto rounded-5 bg-surface-gray-2 py-0.5' : 'space-y-1'">
    <li v-for="(quote, i) in quotes" :key="quote" class="flex min-w-0 items-start gap-2" :class="removable && 'ui-pop py-1 ps-2.5 pe-1'">
      <span class="lucide-corner-down-right size-4 shrink-0 text-ink-gray-5" :class="removable ? 'mt-0.5' : 'mt-px'" aria-hidden="true" />
      <blockquote class="min-w-0 flex-1 text-p-sm" :class="[removable ? 'mt-px text-ink-gray-7' : 'text-ink-gray-5', quotes.length > 1 ? 'line-clamp-1' : 'line-clamp-2']" :title="quote">{{ quote }}</blockquote>
      <Button v-if="removable" variant="ghost" size="xs" icon="lucide-x" :label="`Remove quote: ${quote}`" class="!text-ink-gray-5" @click="$emit('remove', i)" />
    </li>
  </ul>
</template>
