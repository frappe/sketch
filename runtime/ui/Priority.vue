<script setup lang="ts">
// Priority as signal bars, the way trackers show it: urgent is the one that stands out.
import { computed, h } from 'vue'
import { Badge } from 'frappe-ui'
const props = defineProps<{ label: string; iconOnly?: boolean }>()
const level = computed(() => (/urgent|critical|p0/i.test(props.label) ? 4 : /high|p1/i.test(props.label) ? 3 : /medium|normal|p2/i.test(props.label) ? 2 : /low|p3/i.test(props.label) ? 1 : 0))
const Bars = () => level.value === 4
  ? h('span', { class: 'lucide-circle-alert size-3 shrink-0 text-ink-red-6', 'aria-hidden': 'true' })
  : h('svg', { viewBox: '1.5 2 12 11.5', class: 'size-3 shrink-0 text-ink-gray-7', 'aria-hidden': 'true' }, [1, 2, 3].map((n) => h('rect', { x: n * 4 - 2, y: 12 - n * 3, width: 2.5, height: n * 3 + 1, rx: 0.75, fill: 'currentColor', opacity: n <= level.value ? 1 : 0.25 })))
</script>

<template>
  <span v-if="iconOnly" :title="label"><Bars /><span class="sr-only">{{ label }}</span></span>
  <Badge v-else variant="ghost" size="lg" class="-mx-2 min-w-0"><template #prefix><Bars /></template><span class="min-w-0 truncate">{{ label }}</span></Badge>
</template>
