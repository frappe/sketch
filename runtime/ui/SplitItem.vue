<script setup lang="ts">
// One item in a Split's list: a face, a name with its time, a subject and one line of preview.
import { ListRow } from 'frappe-ui/list'
import { keepClick } from './clicks'
import Mark from './Mark.vue'
import type { Tone } from './tones'
defineProps<{ title: string; time?: string; sub?: string; preview?: string; person?: string; company?: string; icon?: string; tone?: Tone; active?: boolean; unread?: boolean }>()
defineOptions({ inheritAttrs: false })
</script>

<template>
  <ListRow v-bind="{ ...$attrs, onClick: ($attrs.onClick as any) ?? (() => {}) }" class="!items-start !gap-x-3 rounded-5 py-3 [&+&]:mt-0.5" :class="active && '!bg-surface-gray-2'" :aria-current="active || undefined">
    <Mark v-if="person || company || icon" :person="person" :company="company" :icon="icon" :tone="tone" size="lg" />
    <span class="min-w-0" :class="!(person || company || icon) && 'col-span-full'">
      <span class="flex items-baseline gap-2"><span class="truncate text-ink-gray-9" :class="unread ? 'text-base-semibold' : 'text-base-medium'">{{ title }}</span><span class="ms-auto shrink-0 text-sm tabular-nums text-ink-gray-5">{{ time }}</span></span>
      <span v-if="sub || $slots.end" class="mt-1.5 flex items-center gap-2"><span class="truncate text-base text-ink-gray-7">{{ sub }}</span><span class="ms-auto flex shrink-0 items-center" @click="keepClick"><slot name="end"><span v-if="unread" class="size-2 rounded-full bg-surface-blue-7" aria-label="Unread" /></slot></span></span>
      <span v-if="preview" class="mt-1.5 block truncate text-sm text-ink-gray-5">{{ preview }}</span>
    </span>
  </ListRow>
</template>
