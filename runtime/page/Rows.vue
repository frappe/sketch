<script setup lang="ts">
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import Rich from './Rich.vue'

// Things with a name, a line about them, and up to two short facts on the right. The facts are columns every row shares,
// as wide as the longest of them, so a short one never breaks into two lines. On a phone they go under the name.
const props = defineProps<{ rows: { title: string; note?: string; meta?: (string | number)[]; badge?: string; tone?: 'green' | 'red' | 'gray' }[] }>()
const facts = computed(() => Math.max(0, ...props.rows.map((row) => row.meta?.length ?? 0)))
const badges = computed(() => props.rows.some((row) => row.badge))
const columns = computed(() => ({
  gridTemplateColumns: ['minmax(200px, 1fr)', ...Array(facts.value).fill('fit-content(180px)'), ...(badges.value ? ['auto'] : [])].join(' '),
}))
</script>

<template>
  <ul class="divide-y divide-outline-gray-1 border-y border-outline-gray-1 sm:grid sm:gap-x-4" :style="columns">
    <li
      v-for="(row, i) in rows"
      :key="i"
      class="flex flex-wrap items-start gap-x-4 gap-y-1 py-3 sm:col-span-full sm:grid sm:[grid-template-columns:subgrid]"
    >
      <div class="min-w-0 basis-full sm:pr-2">
        <p class="text-p-base-medium text-ink-gray-9"><Rich :text="row.title" /></p>
        <p v-if="row.note" class="text-p-base text-ink-gray-6"><Rich :text="row.note" /></p>
      </div>
      <span v-for="n in facts" :key="n" class="text-p-base tabular-nums text-ink-gray-7 sm:min-w-[84px]" :class="row.meta?.[n - 1] == null && 'max-sm:hidden'">
        <Rich :text="String(row.meta?.[n - 1] ?? '')" />
      </span>
      <span v-if="badges" class="sm:min-w-[84px]" :class="!row.badge && 'max-sm:hidden'">
        <Badge v-if="row.badge" :theme="row.tone ?? 'gray'" :label="row.badge" />
      </span>
    </li>
  </ul>
</template>
