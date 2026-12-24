<script setup lang="ts">
// A category, as frappe-ui's outlined Badge. Give it a tone for a coloured dot, or an icon.
import { Badge } from 'frappe-ui'
import Dot from './Dot.vue'
import type { Tone } from './tones'
defineProps<{ label: string; tone?: Tone; icon?: string }>()
</script>

<template>
  <Badge variant="outline" size="lg" :label="label" class="max-w-full">
    <template v-if="icon || tone" #prefix><Dot :tone="tone ?? 'gray'" :icon="icon" /></template>
  </Badge>
</template>
