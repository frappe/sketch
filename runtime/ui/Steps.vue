<script setup lang="ts">
// Where someone is in a set order: a form in parts, an application, an order on its way. frappe-ui's Stepper, across
// the page, or down it where the names would not fit. `at` is the step they are on, counted from 0; past the last one,
// everything is done.
import { computed, ref } from 'vue'
import { useElementSize } from '@vueuse/core'
import { Stepper } from 'frappe-ui/experimental'
const props = defineProps<{ items: { label: string; text?: string }[]; /** Finished steps can be pressed to go back. */ clickable?: boolean; vertical?: boolean }>()
const at = defineModel<number>('at', { required: true })
const box = ref<HTMLElement>()
const { width } = useElementSize(box)
const down = computed(() => props.vertical || (width.value > 0 && width.value < props.items.length * 130))
const steps = computed(() => props.items.map((s, value) => ({ value, label: s.label, description: s.text })))
</script>

<template>
  <div ref="box" :class="down && '-my-2'">
    <Stepper :steps="steps" :model-value="at" :completed="at >= items.length" :clickable="clickable" :vertical="down" @update:model-value="at = Number($event)">
      <!-- Across the page, Stepper has no second line. The text follows the name. -->
      <template v-if="!down && items.some((s) => s.text)" #step-label="{ item, state }">
        <span class="truncate text-sm-medium" :class="state === 'current' ? 'text-ink-gray-9' : state === 'complete' ? 'text-ink-gray-7' : 'text-ink-gray-5'">{{ item.label }}<span v-if="item.description" class="ms-1.5 font-normal text-ink-gray-5">{{ item.description }}</span></span>
      </template>
    </Stepper>
  </div>
</template>
