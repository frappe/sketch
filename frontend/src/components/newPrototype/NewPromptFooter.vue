<script setup lang="ts">
import { Button } from 'frappe-ui'
import { phone } from '../../../../runtime/shared/phone'

/** On a phone it is the sheet's buttons, and the way back is the sheet's own: nothing takes the slot. */
defineProps<{ ready: boolean; copied: boolean; hint: string }>()
defineEmits<{ copy: [] }>()
</script>

<template>
  <div v-if="phone">
    <Button
      :disabled="!ready"
      :icon-left="copied ? 'lucide-check' : 'lucide-copy'"
      :label="copied ? 'Copied' : 'Copy prompt'"
      theme="gray"
      variant="solid"
      @click="$emit('copy')"
    />
    <p aria-live="polite" class="text-center text-p-sm text-ink-gray-6 empty:hidden">{{ hint }}</p>
  </div>
  <div v-else class="shrink-0">
    <div class="flex items-center gap-2">
      <slot />
      <p aria-live="polite" class="ml-auto min-w-0 text-right text-p-xs text-ink-gray-6">{{ hint }}</p>
      <Button
        class="shrink-0"
        :disabled="!ready"
        :icon-left="copied ? 'lucide-check' : 'lucide-copy'"
        :label="copied ? 'Copied' : 'Copy prompt'"
        theme="gray"
        variant="solid"
        @click="$emit('copy')"
      />
    </div>
  </div>
</template>
