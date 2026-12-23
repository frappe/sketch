<script setup lang="ts">
// Facts one under another: an icon and a few words each, or a face when the fact is a person.
import Mark from './Mark.vue'
defineProps<{ items: { icon: string; label: string; person?: boolean }[] }>()
</script>

<template>
  <ul class="space-y-2.5 text-base text-ink-gray-7">
    <li v-for="f in items" :key="f.label" class="flex items-center gap-2"><span :class="f.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" /><Mark v-if="f.person" :person="f.label" size="sm" class="!size-4" /><span class="truncate">{{ f.label }}</span></li>
  </ul>
</template>
