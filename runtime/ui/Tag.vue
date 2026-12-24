<script setup lang="ts">
// A category, as frappe-ui's Tag: a gray fill, or with a tone the outlined one with a coloured dot.
import FrappeTag from './FrappeTag.vue'
import { DOT, type Tone } from './tones'
defineProps<{ label: string; tone?: Tone; icon?: string; size?: 'sm' | 'md' | 'lg' }>()
</script>

<template>
  <FrappeTag :variant="tone && !icon ? 'outline' : 'subtle'" :size="size" :label="label" class="min-w-0 max-w-full !shrink">
    <template v-if="icon || tone" #prefix>
      <span v-if="icon" :class="icon" aria-hidden="true" />
      <span v-else :class="DOT[tone]" class="size-1.5 rounded-full" aria-hidden="true" />
    </template>
  </FrappeTag>
</template>
