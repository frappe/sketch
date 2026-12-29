<script setup lang="ts">
// Where someone is in a set order: a form in parts, an application, an order on its way. frappe-ui's Stepper, across
// the page. Where the names would not fit, it is one line: the step they are on, over a bar in as many parts. `at` is the step they are on, counted from 0; past the last one,
// everything is done.
import { computed, onMounted, ref } from 'vue'
import { useResizeObserver } from '@vueuse/core'
import { Progress } from 'frappe-ui'
import { Stepper } from 'frappe-ui/experimental'
const props = defineProps<{ items: { label: string; text?: string }[]; /** Finished steps can be pressed to go back. */ clickable?: boolean; vertical?: boolean }>()
const at = defineModel<number>('at', { required: true })
const box = ref<HTMLElement>()
const width = ref(0)
// Measured before the first paint, then a frame after a change: a new shape inside the observer would loop.
const measure = () => (width.value = box.value?.clientWidth ?? 0)
onMounted(measure)
useResizeObserver(box, () => requestAnimationFrame(measure))
const tight = computed(() => width.value > 0 && width.value < props.items.length * 130)
// Steps that carry a line of text, or can be pressed, are listed: they are there to be read.
const down = computed(() => props.vertical || (tight.value && (props.clickable || props.items.some((s) => s.text))))
const now = computed(() => Math.min(at.value, props.items.length - 1))
const steps = computed(() => props.items.map((s, value) => ({ value, label: s.label, description: s.text })))
</script>

<template>
  <div ref="box" class="w-full" :class="down && '-my-2'">
    <Progress v-if="tight && !down" class="text-start [&_span]:!self-baseline" size="md" :intervals="items.length" :value="((now + 1) / items.length) * 100" :label="items[now].label">
      <template #hint><span class="text-base text-ink-gray-5">Step {{ now + 1 }} of {{ items.length }}</span></template>
    </Progress>
    <Stepper v-else :steps="steps" :model-value="at" :completed="at >= items.length" :clickable="clickable" :vertical="down" @update:model-value="at = Number($event)">
      <!-- Across the page, Stepper has no second line. The text follows the name. -->
      <template v-if="!down && items.some((s) => s.text)" #step-label="{ item, state }">
        <span class="truncate text-sm-medium" :class="state === 'current' ? 'text-ink-gray-9' : state === 'complete' ? 'text-ink-gray-7' : 'text-ink-gray-5'">{{ item.label }}<span v-if="item.description" class="ms-1.5 font-normal text-ink-gray-5">{{ item.description }}</span></span>
      </template>
    </Stepper>
  </div>
</template>
