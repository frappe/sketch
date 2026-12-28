<script setup lang="ts">
// One setting: what it is on the left, its control on the right. Rows sit in a <Panel flush>. The line between two starts
// at the words, not under the icon.
import { SettingsRow } from 'frappe-ui'
import Mark from './Mark.vue'
import type { Tone } from './tones'
defineProps<{ title: string; text?: string; icon?: string; tone?: Tone; person?: string; company?: string }>()
</script>

<template>
  <div class="mx-3 flex min-h-16 items-center gap-3 [&+&>:last-child]:border-t [&+&>:last-child]:border-outline-gray-1">
    <Mark v-if="icon || person || company" :icon="icon" :tone="tone" :person="person" :company="company" size="lg" />
    <SettingsRow :title="title" :description="text" class="min-h-16 min-w-0 flex-1">
      <div class="flex items-center gap-2"><slot /></div>
    </SettingsRow>
  </div>
</template>
