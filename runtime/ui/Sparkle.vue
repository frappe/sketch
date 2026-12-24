<script setup lang="ts">
// The assistant's icon, lucide's sparkles. While `live`, the star turns and the two small marks blink in turn. It rests as the plain icon.
import { addStyles } from './styles'
defineProps<{ live?: boolean }>()
addStyles()
</script>

<template>
  <svg viewBox="0 0 24 24" class="shrink-0" :class="live && 'ui-sparkle'" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z" />
    <path d="M20 2v4M22 4h-4" /><circle cx="4" cy="20" r="2" />
  </svg>
</template>
