<script setup lang="ts">
import { Button } from 'frappe-ui'
import { phone } from '../../../../runtime/shared/phone'

/**
 * Under a question: Back and Copy on the left, the ways forward on the right. Back keeps its hover surface inside the content's edge.
 * On a phone it is the sheet's buttons: the way forward on top, the other two in one row under it, and Back is the sheet's own.
 */
defineProps<{ ready: boolean; copied: boolean; hint: string; next: string; canGo: boolean; skip?: boolean }>()
defineEmits<{ back: []; copy: []; skip: []; next: [] }>()
</script>

<template>
  <div v-if="phone">
    <div class="flex gap-2">
      <Button
        :disabled="!ready"
        :icon-left="copied ? 'lucide-check' : 'lucide-copy'"
        :label="copied ? 'Copied' : 'Copy prompt'"
        theme="gray"
        variant="subtle"
        @click="$emit('copy')"
      />
      <Button v-if="skip" label="Skip" theme="gray" variant="subtle" @click="$emit('skip')" />
    </div>
    <Button :disabled="!canGo" :label="next" theme="gray" variant="solid" @click="$emit('next')" />
    <p aria-live="polite" class="text-center text-p-sm text-ink-gray-6 empty:hidden">{{ hint }}</p>
  </div>
  <div v-else class="shrink-0">
    <p v-if="hint" aria-live="polite" class="mb-2 text-right text-p-xs text-ink-gray-6">{{ hint }}</p>
    <div class="flex items-center gap-2">
      <Button class="shrink-0" icon-left="lucide-chevron-left" label="Back" theme="gray" variant="ghost" @click="$emit('back')" />
      <Button
        class="shrink-0"
        :disabled="!ready"
        :icon-left="copied ? 'lucide-check' : 'lucide-copy'"
        :label="copied ? 'Copied' : 'Copy prompt'"
        theme="gray"
        variant="ghost"
        @click="$emit('copy')"
      />
      <Button v-if="skip" class="ml-auto shrink-0" label="Skip" theme="gray" variant="ghost" @click="$emit('skip')" />
      <Button
        class="shrink-0"
        :class="skip ? '' : 'ml-auto'"
        :disabled="!canGo"
        :label="next"
        theme="gray"
        variant="solid"
        @click="$emit('next')"
      />
    </div>
  </div>
</template>
