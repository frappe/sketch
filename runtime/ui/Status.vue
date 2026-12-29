<script setup lang="ts">
// A state, as frappe-ui's ghost Badge with a dot. The tone is guessed from the word unless you pass one. `ring` marks a
// stage rather than a state.
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import Dot from './Dot.vue'
import { stageTone, toneOf, type Tone } from './tones'
const props = defineProps<{ label: string; tone?: Tone; icon?: string; ring?: boolean }>()
const tint = computed(() => props.tone ?? (props.ring ? stageTone : toneOf)(props.label))
</script>

<template>
  <!-- A ghost Badge has no fill, so its side padding hangs outside: the dot starts where the text above it starts.
       The label is in a span of the kit's own: the Badge of frappe-ui 1.1.0 cuts a long one off with no ellipsis. -->
  <Badge data-status variant="ghost" size="lg" class="-mx-2 min-w-0">
    <template #prefix><Dot :tone="tint" :icon="icon" :ring="ring" /></template>
    <span class="min-w-0 truncate">{{ label }}</span>
  </Badge>
</template>
