<template>
  <div data-slot="kanban-cards">
    <div
      v-if="ctx.loading()"
      class="flex flex-col gap-2"
      data-slot="kanban-loading"
    >
      <Skeleton v-for="n in 3" :key="n" class="h-[4.5rem] rounded-6" />
    </div>
    <template v-else>
      <!-- Cards slide to their new places when the drop slot moves. A card
           that arrives by a data change fades in; one put down by a drag
           does not, as its glide already brought it. -->
      <TransitionGroup
        name="kanban"
        tag="div"
        role="list"
        :aria-label="column.props.label"
        class="flex flex-col gap-2"
      >
        <template v-for="(item, index) in items" :key="ctx.drag.keyOf(item)">
          <!-- A card lifted by a pointer leaves a plain slot; the copy under
               the pointer carries its content. -->
          <div
            v-if="isPlaceholder(item)"
            role="listitem"
            data-slot="kanban-card"
            :data-key="ctx.drag.keyOf(item)"
            data-dragging=""
            data-state="pointer"
            class="shrink-0 rounded-6 bg-surface-gray-2"
            :style="{ height: `${ctx.lifted.height}px` }"
          />
          <slot v-else :item="item" :index="index">
            <KanbanCard :item="item" />
          </slot>
        </template>
      </TransitionGroup>
      <div v-if="!items.length && $slots.empty" data-slot="kanban-empty">
        <slot name="empty" />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onBeforeUnmount, TransitionGroup, type VNode } from 'vue'
import { Skeleton } from 'frappe-ui'
import KanbanCard from './KanbanCard.vue'
import { useKanbanColumn, useKanbanContext } from './kanban-context'
import type { KanbanCardsSlotProps, KanbanItem } from './types'

const slots = defineSlots<{
  /** One card per item. Render a `KanbanCard` for it. */
  default?: (props: KanbanCardsSlotProps) => unknown
  /** Shown when the column has no items. Without it, the column stays blank. */
  empty?: () => unknown
}>()

const ctx = useKanbanContext()
const column = useKanbanColumn()

// The drag preview draws the held card with this same slot.
column.renderCard = (props) =>
  slots.default
    ? (slots.default(props) as VNode[])
    : [h(KanbanCard, { item: props.item })]
onBeforeUnmount(() => (column.renderCard = undefined))

const items = computed(() => ctx.itemsIn(column.props.value))

const isPlaceholder = (item: KanbanItem) =>
  ctx.drag.state.mode === 'pointer' &&
  ctx.drag.keyOf(item) === ctx.drag.dragKey.value
</script>
