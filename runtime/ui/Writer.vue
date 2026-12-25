<script setup lang="ts">
// A page to write on: a note, a doc, a post. Two frappe-ui Textareas in their ghost look, sized as a title and a text
// and growing with what is typed, so it reads as a page and never as a form.
import { Textarea } from 'frappe-ui'
withDefaults(defineProps<{ titlePlaceholder?: string; placeholder?: string }>(), { titlePlaceholder: 'Untitled', placeholder: 'Start writing' })
const title = defineModel<string>('title')
const text = defineModel<string>()
const PLAIN = '!min-h-0 !p-0 resize-none overflow-hidden [field-sizing:content]'
</script>

<template>
  <div data-writer class="flex min-w-0 flex-col gap-3">
    <Textarea v-if="title !== undefined" v-model="title" variant="ghost" :rows="1" aria-label="Title" :placeholder="titlePlaceholder" :class="PLAIN" class="!text-3xl-semibold !text-ink-gray-9" @keydown.enter.prevent />
    <Textarea v-model="text" variant="ghost" :rows="12" aria-label="Text" :placeholder="placeholder" :class="PLAIN" class="!min-h-[18rem] !text-p-base !text-ink-gray-8" />
  </div>
</template>
