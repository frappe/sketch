<script setup lang="ts">
import { computed } from 'vue'

// `code` and **strong** inside a line of text, and code inside strong. A code too long for a phone may break.
const props = withDefaults(defineProps<{ text: string; codeSize?: string }>(), { codeSize: 'text-sm' })
// Splitting on the marks leaves the marked runs at the odd places. Strong holds code whole, so an asterisk in the code
// does not end it, and a backtick with no partner is a letter.
const parts = computed(() =>
  props.text
    .split(/(\*\*(?:`[^`]+`|[^*`]|`(?![^`]+`))+\*\*|`[^`]+`)/)
    .map((run, i) => (i % 2 === 0 ? { text: run } : run[0] === '`' ? { code: run.slice(1, -1) } : { strong: run.slice(2, -2) })),
)
</script>

<template>
  <template v-for="(part, i) in parts" :key="i">
    <code v-if="part.code" class="rounded-1 bg-surface-gray-2 px-1 py-px font-mono" :class="[codeSize, part.code.length > 24 ? '[overflow-wrap:anywhere]' : 'whitespace-nowrap']">{{ part.code }}</code>
    <strong v-else-if="part.strong" class="font-medium text-ink-gray-9"><Rich :text="part.strong" :code-size="codeSize" /></strong>
    <template v-else>{{ part.text }}</template>
  </template>
</template>
