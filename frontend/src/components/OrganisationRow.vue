<script setup lang="ts">
/**
 * One row of Settings → Organisation: a member, an invited address or somebody removed. The same row as an agent's in
 * `SettingsAgents.vue`. What can be done about them goes in the slot, at the right edge.
 */
import { Avatar } from 'frappe-ui'
import { avatarTheme } from '../../../runtime/shared/avatarTheme'

defineProps<{ title: string; detail: string; image?: string; username?: string; you?: boolean }>()
</script>

<template>
  <li class="flex items-center gap-3 py-3">
    <Avatar
      class="shrink-0"
      :image="image"
      :label="title"
      size="xl"
      :theme="username ? avatarTheme(username) : 'gray'"
    />
    <div class="min-w-0 flex-1">
      <!-- "(you)" never gives way to a long name, as in the Share dialog. -->
      <p class="flex min-w-0 text-base-medium text-ink-gray-8" :title="title">
        <span class="truncate">{{ title }}</span>
        <span v-if="you" class="shrink-0 whitespace-pre font-normal text-ink-gray-5"> (you)</span>
      </p>
      <p class="mt-0.5 truncate text-p-sm text-ink-gray-5" :title="detail">{{ detail }}</p>
    </div>
    <div class="flex shrink-0 items-center gap-1.5"><slot /></div>
  </li>
</template>
