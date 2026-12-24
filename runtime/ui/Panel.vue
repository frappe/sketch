<script setup lang="ts">
// One framed topic: a title with one line under it, then its content. `flush` lets rows run to the edge.
// `bare` is a title over cards that have their own edges. A Chart or a Goal is a Panel too: inside another one it is a
// gray block, or just its content when it is all that panel holds.
import { computed, inject, provide } from 'vue'
import { Button } from 'frappe-ui'
import { IN_COLUMN, tellGround, useGround, useSurface } from './surfaces'
const props = defineProps<{ title?: string; sub?: string; icon?: string; count?: number | string; to?: string; toLabel?: string; flush?: boolean; bare?: boolean }>()
const ground = useGround()
const { drawn, card } = useSurface()
const column = inject(IN_COLUMN, false)
provide(IN_COLUMN, false)
const open = computed(() => props.bare || column)
tellGround(computed(() => (open.value ? ground?.value : drawn.value)))
</script>

<template>
  <section class="flex min-w-0 flex-col" :data-ground="open ? undefined : drawn" :class="[!open && ['overflow-hidden rounded-6', card], column && '[&:not(:first-child)]:pt-3']">
    <header v-if="title || $slots.actions" class="flex shrink-0 items-start gap-3" :class="open ? 'pb-3' : sub ? 'ps-4 pe-3 pt-4 pb-3.5' : 'min-h-[3.25rem] ps-4 pe-3 pt-4 pb-3'">
      <div class="min-w-0 flex-1">
        <h2 class="flex h-5 items-center gap-2 text-lg-semibold text-ink-gray-9">
          <span v-if="icon" :class="icon" class="size-4 shrink-0 text-ink-gray-6" aria-hidden="true" /><span class="truncate">{{ title }}</span>
          <span v-if="count !== undefined" class="text-base font-normal tabular-nums text-ink-gray-5">{{ count }}</span>
        </h2>
        <p v-if="sub" class="mt-1.5 text-base text-ink-gray-5">{{ sub }}</p>
      </div>
      <div class="flex h-5 shrink-0 items-center gap-1">
        <slot name="actions" />
        <Button v-if="to" variant="ghost" :route="to" :label="toLabel ?? 'View all'" icon-right="lucide-chevron-right" />
      </div>
    </header>
    <div class="flex min-w-0 flex-1 flex-col" :data-panel-body="open ? undefined : flush ? 'flush' : ''" :class="open ? column && flush && '-mx-3' : flush ? ['px-1 pb-1', !title && !$slots.actions && 'pt-1'] : title ? 'px-4 pb-4' : 'p-4'"><slot /></div>
    <!-- The foot is a gray strip inside the frame, for a total or what to do next. -->
    <footer v-if="$slots.footer" class="py-3 [&>button+button]:ms-2" :class="open ? '' : ['px-4', drawn === 'outline' ? 'bg-surface-gray-1' : 'border-t border-outline-gray-2']"><slot name="footer" /></footer>
  </section>
</template>
