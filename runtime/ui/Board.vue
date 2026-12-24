<script setup lang="ts" generic="T extends { id: any }">
// Columns of one height that share the width, so four or five stages fit without scrolling. Drag a card to move it.
// `columns="plain"` drops their gray fill: the cards then stand on the page.
import { computed, ref } from 'vue'
import { Button, ScrollArea } from 'frappe-ui'
import { tellGround } from './surfaces'
import { INK, stageTone, type Tone } from './tones'
const props = withDefaults(defineProps<{ stages: { value: string; label: string; tone?: Tone; note?: string }[]; items: T[]; stageOf: (item: T) => string; onAdd?: (stage: string) => void; columns?: 'gray' | 'plain' }>(), { columns: 'gray' })
const emit = defineEmits<{ move: [item: T, stage: string] }>()
const stacks = computed(() => props.stages.map((s) => ({ ...s, items: props.items.filter((i) => props.stageOf(i) === s.value) })))
tellGround(computed(() => (props.columns === 'gray' ? 'gray' : undefined)))
const held = ref<T | null>(null)
const over = ref<string | null>(null)
function drop(stage: string) {
  if (held.value && props.stageOf(held.value as T) !== stage) emit('move', held.value as T, stage)
  held.value = null
  over.value = null
}
</script>

<template>
  <div class="-mx-3 flex min-h-0 flex-1 overflow-x-auto px-3 pb-3 sm:-mx-5 sm:px-5 sm:pb-5" :class="columns === 'gray' ? 'gap-3' : 'gap-5'">
    <section
      v-for="c in stacks" :key="c.value" :data-ground="columns === 'gray' ? 'gray' : undefined"
      class="flex min-w-[13rem] flex-1 flex-col rounded-6 transition-colors max-sm:min-w-[17rem]" :class="[columns === 'plain' && '-mx-2', over === c.value ? 'bg-surface-gray-2' : columns === 'gray' && 'bg-surface-gray-1']"
      @dragover.prevent="over = c.value" @dragleave.self="over = null" @drop="drop(c.value)"
    >
      <header class="flex h-10 shrink-0 items-center gap-2 ps-3.5 pe-2">
        <span class="size-3 shrink-0 rounded-full border-[3px]" :style="{ borderColor: INK[c.tone ?? stageTone(c.label)] }" aria-hidden="true" />
        <h2 class="truncate text-base-medium text-ink-gray-9">{{ c.label }}</h2>
        <span class="text-base tabular-nums text-ink-gray-5">{{ c.items.length }}</span>
        <span class="ms-auto truncate text-sm tabular-nums text-ink-gray-5"><slot name="column-end" :stage="c">{{ c.note }}</slot></span>
        <Button v-if="onAdd" variant="ghost" icon="lucide-plus" :label="`Add to ${c.label}`" @click="onAdd(c.value)" />
      </header>
      <ScrollArea class="min-h-0 flex-1" viewport-class="px-2 pt-1 pb-2">
        <div class="space-y-2">
          <div v-for="item in c.items" :key="item.id" draggable="true" :class="held?.id === item.id && 'opacity-40'" @dragstart="held = item" @dragend="held = null; over = null"><slot :item="item" /></div>
          <p v-if="!c.items.length" class="grid h-20 place-items-center rounded-5 border border-dashed border-outline-gray-2 text-sm text-ink-gray-5">Nothing here</p>
        </div>
      </ScrollArea>
    </section>
  </div>
</template>
