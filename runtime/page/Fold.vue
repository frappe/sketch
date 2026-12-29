<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import Rich from './Rich.vue'

// Detail some readers need, folded under a line that says what is inside. The browser's own <details>, so finding
// a word on the page opens it. Printing opens it too.
defineProps<{ summary: string }>()
const root = ref<HTMLDetailsElement>()
const open = () => (root.value!.open = true)
onMounted(() => window.addEventListener('beforeprint', open))
onBeforeUnmount(() => window.removeEventListener('beforeprint', open))
</script>

<template>
  <details ref="root" class="group border-y border-outline-gray-1">
    <summary class="flex cursor-pointer list-none items-center justify-between gap-3 py-3 text-base text-ink-gray-8 hover:text-ink-gray-9 [&::-webkit-details-marker]:hidden">
      <span class="min-w-0"><Rich :text="summary" /></span>
      <span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-5 transition-transform group-open:rotate-180 motion-reduce:transition-none" aria-hidden="true" />
    </summary>
    <div class="pb-5 pt-1"><slot /></div>
  </details>
</template>
