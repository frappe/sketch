<script setup lang="ts">
// A quiet outlined chip for a category. Give it a tone for a coloured dot, or an icon.
import { Badge } from 'frappe-ui'
import { DOT, type Tone } from './tones'
defineProps<{ label: string; tone?: Tone; icon?: string }>()
</script>

<template>
  <Badge variant="outline" size="lg" :label="label" class="max-w-full !gap-1.5 !text-sm !tracking-normal !text-ink-gray-7 [&>*:first-child]:!size-auto">
    <template v-if="icon || tone" #prefix>
      <span v-if="icon" :class="icon" class="size-3.5 text-ink-gray-5" aria-hidden="true" />
      <span v-else :class="DOT[tone!]" class="size-2 rounded-full" aria-hidden="true" />
    </template>
  </Badge>
</template>
