<script setup lang="ts">
import { computed, useSlots } from 'vue'
import { RED } from './colours'
import HandNote from './HandNote.vue'
import Heading from './Heading.vue'
import Rich from './Rich.vue'

// Steps in order. `mark` is the step the page is about (from 0), `pen` a few words in pen that point at it.
// Across the page up to six, down it for more, and always down it on a phone.
// With an `example` in any step they are read, not glanced at: numbered, down the page, with room for sentences. A
// picture of the third example goes in the slot `example-3`.
const props = defineProps<{ steps: { title: string; text?: string; tag?: string; example?: string }[]; mark?: number; pen?: string }>()
const slots = useSlots()
const drawn = (i: number) => !!slots[`example-${i + 1}`]
const long = computed(() => props.steps.some((step, i) => step.example || drawn(i)))
const across = computed(() => props.steps.length <= 6)
const columns = computed(() => ({ gridTemplateColumns: `repeat(${props.steps.length}, minmax(0, 1fr))` }))
// The words go on the side of the marked step with more room, and take their own row, however many lines they need.
const before = computed(() => props.mark! > (props.steps.length - 1) / 2)
const place = computed(() => ({ gridColumn: before.value ? `1 / ${props.mark! + 1}` : `${props.mark! + 1} / -1` }))

// `check` reports this line, so the agent learns why its words are not on the page.
if (props.pen && !props.steps[props.mark ?? -1]) console.error('<Steps> has `pen` and no step to point it at: set `mark` to the step, counted from 0')
</script>

<template>
  <ol v-if="long">
    <li v-for="(step, i) in steps" :key="i" class="relative flex gap-4 pb-10 last:pb-0">
      <span v-if="i < steps.length - 1" class="absolute bottom-1 left-3.5 top-8 w-px bg-surface-gray-3" aria-hidden="true" />
      <span
        class="flex size-7 shrink-0 items-center justify-center rounded-full text-base-medium tabular-nums"
        :class="i === mark ? 'bg-surface-red-2 text-ink-red-7' : 'bg-surface-gray-2 text-ink-gray-8'"
        aria-hidden="true"
      >{{ i + 1 }}</span>
      <div class="min-w-0 flex-1 pt-0.5">
        <Heading :level="3"><Rich :text="step.title" /></Heading>
        <HandNote v-if="pen && i === mark" points="left" class="mt-1">{{ pen }}</HandNote>
        <p v-if="step.text" class="mt-2 text-p-base text-ink-gray-7"><Rich :text="step.text" /></p>
        <p v-if="step.tag" class="mt-1 text-p-sm text-ink-gray-8"><Rich :text="step.tag" /></p>
        <div v-if="step.example || drawn(i)" class="mt-3 rounded-4 bg-surface-gray-1 p-3">
          <p class="text-p-sm text-ink-gray-6"><Rich :text="step.example ? `**Example:** ${step.example}` : '**Example**'" /></p>
          <div v-if="drawn(i)" class="mt-3"><slot :name="`example-${i + 1}`" /></div>
        </div>
      </div>
    </li>
  </ol>
  <div v-else class="rounded-5 bg-surface-gray-1 p-5">
    <div v-if="across && pen && steps[mark ?? -1]" class="hidden min-h-10 sm:grid" :style="columns">
      <div class="z-10 flex pb-1.5" :class="before ? '-mr-[30px] justify-end' : ''" :style="place">
        <HandNote :flip="!before">{{ pen }}</HandNote>
      </div>
    </div>
    <ol class="grid grid-cols-1" :class="across && 'sm:auto-cols-fr sm:grid-flow-col sm:grid-cols-none'">
      <li v-for="(step, i) in steps" :key="i" class="relative grid grid-cols-[28px_minmax(0,1fr)] pb-5 last:pb-0" :class="across && 'sm:block sm:pb-0 sm:pr-3'">
        <span v-if="i < steps.length - 1" class="absolute left-[7px] top-4 h-full w-px bg-surface-gray-4" :class="across && 'sm:top-[7px] sm:h-px sm:w-full'" aria-hidden="true" />
        <span
          class="relative mt-1 block size-[15px] rounded-full border-2"
          :class="[across && 'sm:mt-0', i === mark ? ['border-[var(--chart-categorical-9)]', RED] : 'border-outline-gray-4 bg-surface-base']"
          aria-hidden="true"
        />
        <div class="min-w-0" :class="across && 'sm:mt-3'">
          <p class="text-p-base-medium text-ink-gray-9"><Rich :text="step.title" /></p>
          <p v-if="step.text" class="text-p-sm text-ink-gray-6"><Rich :text="step.text" /></p>
          <p v-if="step.tag" class="mt-1 text-p-sm text-ink-gray-8"><Rich :text="step.tag" /></p>
          <HandNote v-if="pen && i === mark" points="left" class="mt-1" :class="across && 'sm:hidden'">{{ pen }}</HandNote>
        </div>
      </li>
    </ol>
  </div>
</template>
