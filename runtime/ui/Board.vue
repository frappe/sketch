<script setup lang="ts" generic="T extends { id: any }">
// Stages side by side on frappe-ui's Kanban: columns of 280 to 320px that scroll sideways when they do not fit. Cards
// move by mouse, touch or keyboard. `columns="gray"` fills the columns.
import { computed, defineComponent, provide, ref } from 'vue'
import { Button, Tooltip } from 'frappe-ui'
import { useRouter } from 'vue-router'
import { Kanban, KanbanCard, KanbanCards, KanbanColumn, type KanbanColumnProps, type KanbanItem, type KanbanMoveEvent } from './kanban'
import { BOARD_LINK, tellGround } from './surfaces'
import { stageTone, type Tone } from './tones'
const props = withDefaults(defineProps<{ stages: { value: string; label: string; tone?: Tone; note?: string }[]; items: T[]; stageOf: (item: T) => string; onAdd?: (stage: string) => void; columns?: 'gray' | 'plain' }>(), { columns: 'plain' })
const emit = defineEmits<{ move: [item: T, stage: string] }>()
tellGround(computed(() => (props.columns === 'gray' ? 'gray' : undefined)))
// Kanban's dots come in six colours.
const NEAREST: Partial<Record<Tone, Tone>> = { cyan: 'blue', teal: 'green', pink: 'violet', orange: 'amber' }
const colorOf = (s: { label: string; tone?: Tone }) => { const tone = s.tone ?? stageTone(s.label); return (NEAREST[tone] ?? tone) as KanbanColumnProps['color'] }

// Where a dropped card was put, by id: the app keeps the stage, the board keeps the place in the column.
const places = ref(new Map<any, number>())
const cards = computed(() => {
  const all = props.items.map((item) => ({ id: item.id, title: (item as any).title ?? (item as any).name, stage: props.stageOf(item), item }))
  return props.stages.flatMap((s) => {
    const column = all.filter((c) => c.stage === s.value)
    for (const [id, place] of places.value) {
      const at = column.findIndex((c) => c.id === id)
      if (at >= 0) column.splice(place, 0, ...column.splice(at, 1))
    }
    return column
  })
})
// A card in a stage the board does not have is on no column (`check` reads this).
const off = computed(() => {
  const lost = props.items.map(props.stageOf).filter((stage) => !props.stages.some((s) => s.value === stage))
  return lost.length ? `${lost.length} of the board's cards show nowhere: "${lost[0]}" is not one of its stages` : undefined
})
function move({ item, from, to, index }: KanbanMoveEvent) {
  places.value.delete(item.id)
  places.value.set(item.id, index)
  if (from !== to) emit('move', item.item, to as string)
}

// A link cannot be dragged, so a BoardCard with `to` tells the board, which opens it on a click or Enter.
const router = useRouter()
const links = new Map<any, string>()
const Place = defineComponent({
  props: ['id'],
  setup(place, { slots }) {
    provide(BOARD_LINK, (to?: string) => (to ? links.set(place.id, to) : links.delete(place.id)))
    return () => slots.default?.()
  },
})
const open = (card: KanbanItem) => links.get(card.id) && router.push(links.get(card.id)!)
</script>

<template>
  <Kanban
    :items="cards" group-by="stage" item-key="id" :data-off="off" :variant="columns === 'gray' ? 'subtle' : 'ghost'"
    class="-mx-3 flex-1 px-1 pb-3 sm:-mx-5 sm:pb-5" :class="columns === 'gray' ? 'sm:px-5' : 'sm:px-3'" @move="move" @activate="open"
  >
    <KanbanColumn v-for="s in stages" :key="s.value" :value="s.value" :label="s.label" :color="colorOf(s)" :data-ground="columns === 'gray' ? 'gray' : undefined">
      <template v-if="onAdd || s.note || $slots['column-end']" #header-actions>
        <span class="truncate text-sm tabular-nums text-ink-gray-5"><slot name="column-end" :stage="s">{{ s.note }}</slot></span>
        <Tooltip v-if="onAdd" text="Add"><Button variant="ghost" size="xs" icon="lucide-plus" :label="`Add to ${s.label}`" @click="onAdd(s.value)" /></Tooltip>
      </template>
      <KanbanCards v-slot="{ item: card }">
        <KanbanCard :item="card" class="!p-0 [&>*]:!shadow-none"><Place :id="card.id"><slot :item="card.item" /></Place></KanbanCard>
      </KanbanCards>
    </KanbanColumn>
  </Kanban>
</template>
