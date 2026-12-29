<script setup lang="ts">
// A table whose header, cells and gutters always line up. Describe the columns; each type draws itself.
import { computed, onMounted, onUpdated, ref, watch } from 'vue'
import { useElementSize } from '@vueuse/core'
import { Button, Progress, Skeleton } from 'frappe-ui'
import { List, ListCell, ListGroup, ListHeader, ListHeaderCell, ListHeaderCellSort, ListRow, ListRows } from 'frappe-ui/list'
import { keepClick } from './clicks'
import { isKnown, isRight, onPhone, tracks, type Column, type Row } from './columns'
import { day, missing } from './formats'
import { intoGroups } from './groups'
import Dot from './Dot.vue'
import Mark from './Mark.vue'
import People from './People.vue'
import Priority from './Priority.vue'
import Status from './Status.vue'
import Tag from './Tag.vue'
import { useGutter } from './surfaces'
import { stageTone, type Tone } from './tones'

const props = withDefaults(defineProps<{
  rows: Row[]; columns: Column[]; to?: (row: Row) => string
  /** Bands the rows under headings, in this order. */
  groups?: { value: any; label: string; icon?: string; tone?: Tone }[]; groupBy?: string
  selectable?: boolean; loading?: boolean; rowKey?: string; currency?: string
}>(), { rowKey: 'id', currency: 'USD' })
const selection = defineModel<string[]>('selection', { default: () => [] })
const emit = defineEmits<{ open: [row: Row] }>()

// Under a heading that says "In office", a column that says it again on every row is noise.
const shown = computed(() => props.columns.filter((c, i) => !i || !props.groups || c.key !== props.groupBy))
const unknown = computed(() => props.columns.find((c) => !isKnown(c)))
const slots = defineSlots<any>()
const money = computed(() => new Intl.NumberFormat('en-US', { style: 'currency', currency: props.currency, maximumFractionDigits: 0 }))
const text = (c: Column, r: Row) => {
  const v = r[c.key]
  if (c.format) return c.format(v, r)
  if (missing(v)) return '–'
  if (c.type === 'money') return money.value.format(v)
  if (c.type === 'number') return typeof v === 'number' ? v.toLocaleString('en-US') : v
  if (c.type === 'date') return day(v)
  return String(v)
}

const gutter = useGutter()
const box = ref<HTMLElement>()
const { width } = useElementSize(box)
// The buttons of a row get a column as wide as the widest of them, in rem, so they never cover the figure before them.
const buttons = ref(1.75)
function measure() {
  const wide = Math.max(0, ...[...(box.value?.querySelectorAll('[data-row-actions]') ?? [])].map((el) => el.getBoundingClientRect().width))
  if (wide && Math.abs(wide / 16 - buttons.value) > 0.05) buttons.value = wide / 16
}
onMounted(measure)
onUpdated(measure)
watch(width, measure, { flush: 'post' })
// What is left for the columns, in rem, after the gaps, the gutters, the ticks and the buttons.
const room = computed(() => {
  if (!width.value) return
  const actions = slots.actions ? buttons.value : 0
  return width.value / 16 - actions - (shown.value.length - (actions ? 0 : 1)) * 1.25 - 1.5 - (props.selectable ? 2.25 : 0)
})
// Columns that are mostly dashes; `check` says so.
const blank = computed(() => (props.rows.length < 6 ? [] : shown.value.slice(1).filter((c) => props.rows.filter((r) => ['', '–', '-', '—'].includes(text(c, r).trim())).length > props.rows.length * 0.6)).map((c) => c.label))
const phoneColumn = computed(() => onPhone(shown.value.slice(1)))
// Words take the width they need. A bar fills the width it is given, and a cell of the page's own may too.
const phoneWidth = (c: Column) => (c.type === 'progress' || slots[`cell-${c.key}`] ? 'minmax(5.5rem,7rem)' : 'fit-content(7rem)')
const template = computed(() => ({
  base: ['minmax(0,1fr)', ...(phoneColumn.value ? [phoneWidth(phoneColumn.value)] : [])],
  md: [...tracks(shown.value, props.rows, text, room.value), ...(slots.actions ? [`${buttons.value.toFixed(2)}rem`] : [])],
}))
const twoLines = computed(() => shown.value[0]?.sub)
const sort = ref<{ key: string; dir: 'asc' | 'desc' } | null>(null)
function toggle(c: Column) {
  sort.value = sort.value?.key !== c.key ? { key: c.key, dir: 'asc' } : sort.value.dir === 'asc' ? { key: c.key, dir: 'desc' } : null
}
const sorted = computed(() => {
  const s = sort.value
  if (!s) return props.rows
  // A row with no value has no place in the order: it goes last, whichever way it runs.
  const [some, none] = [props.rows.filter((r) => !missing(r[s.key])), props.rows.filter((r) => missing(r[s.key]))]
  return [...some.sort((a, b) => (a[s.key] > b[s.key] ? 1 : a[s.key] < b[s.key] ? -1 : 0) * (s.dir === 'asc' ? 1 : -1)), ...none]
})
const bands = computed(() => props.groups && props.groupBy
  ? intoGroups(sorted.value, props.groups, (r) => r[props.groupBy!])
  : [{ value: null, label: '', items: sorted.value } as any])
const closed = ref(new Set<any>())
const flip = (v: any) => { const next = new Set(closed.value); next.has(v) ? next.delete(v) : next.add(v); closed.value = next }

// Every bar in a column ends at the same place: its figures share the width of the longest one.
const progress = (c: Column, r: Row) => c.format ? c.format(r[c.key], r) : missing(r[c.key]) ? '–' : (c.max && c.max(r) !== 100 ? `${r[c.key]}/${c.max(r)}` : `${Math.round(r[c.key])}%`)
const figures = (c: Column) => `${Math.max(4, ...props.rows.map((r) => progress(c, r).length))}ch`
const iconOf = (c: Column, r: Row) => (missing(r[c.key]) ? undefined : typeof c.icon === 'function' ? c.icon(r) : c.icon)
const INKS: Record<string, string> = { red: 'text-ink-red-6', amber: 'text-ink-amber-6', green: 'text-ink-green-6', gray: 'text-ink-gray-5' }
const hide = (c: Column, i: number) => i > 0 && c !== phoneColumn.value && 'max-md:hidden'
const link = (r: Row) => (props.to ? { route: props.to(r) } : { onClick: () => emit('open', r) })
</script>

<template>
  <!-- -mx-3 with list-row-px-3: the hover surface runs past the text, so header, cells and page edge share one line. A flush Panel has that room already. -->
  <div ref="box" data-table :data-blank="blank.join('|') || undefined" :data-off="unknown && `the column &quot;${unknown.label}&quot; asks for the type &quot;${unknown.type}&quot;, which DataTable does not have`" class="-mx-3" :class="gutter === 'flush' && '[[data-panel-body]>&]:mx-0'">
    <List v-model:selection="selection" :columns="template" :selectable="selectable" :row-height="twoLines ? 56 : 44" class="list-gap-5 list-row-px-3">
      <ListHeader class="sticky top-0 z-10 bg-surface-base max-md:hidden">
        <template v-for="(c, i) in shown" :key="c.key">
          <ListHeaderCellSort v-if="c.sortable" :direction="sort?.key === c.key ? sort.dir : null" :align="isRight(c) ? 'end' : 'start'" class="[&_*]:!font-normal !font-normal" @click="toggle(c)">{{ c.label }}</ListHeaderCellSort>
          <ListHeaderCell v-else :class="[isRight(c) && 'justify-end text-end']">{{ c.label }}</ListHeaderCell>
        </template>
        <ListHeaderCell v-if="$slots.actions" />
      </ListHeader>
      <div v-if="loading" aria-busy="true"><div v-for="n in 6" :key="n" class="mx-3 flex items-center gap-3 border-b border-outline-gray-1" :class="twoLines ? 'h-14' : 'h-11'"><Skeleton class="size-7 rounded-full" /><Skeleton class="h-3 w-40" /><Skeleton class="ms-auto h-3 w-24" /><Skeleton class="h-3 w-16" /></div></div>
      <ListGroup v-for="g in loading ? [] : bands" :key="g.value" :aria-label="g.label" class="[&>[data-slot=list-group-header]]:!h-auto [&>[data-slot=list-group-header]]:!ps-3">
        <template v-if="groups" #label>
          <Button class="mb-1 mt-3 !h-9 w-full !justify-start !bg-surface-gray-1 !px-2.5" :aria-expanded="!closed.has(g.value)" @click="flip(g.value)">
            <template #prefix><span class="lucide-chevron-down size-4 text-ink-gray-5 transition-transform" :class="closed.has(g.value) && '-rotate-90'" aria-hidden="true" /></template>
            <span class="flex items-center gap-2 text-base-medium text-ink-gray-8"><Dot ring :tone="g.tone ?? stageTone(g.label)" :icon="g.icon" />{{ g.label }}</span>
            <template #suffix><span class="text-base tabular-nums text-ink-gray-5">{{ g.items.length }}</span></template>
          </Button>
        </template>
        <ListRows v-if="!closed.has(g.value)" :items="g.items" v-slot="{ item }">
          <ListRow :value="String(item[rowKey])" v-bind="link(item)">
            <ListCell v-for="(c, i) in shown" :key="c.key" :class="[hide(c, i), isRight(c) && 'justify-end', c === phoneColumn && 'max-md:justify-end']" @click="keepClick">
              <slot :name="`cell-${c.key}`" :row="item" :value="item[c.key]">
                <div v-if="i === 0" class="flex min-w-0 items-center gap-3">
                  <Mark v-if="c.mark" v-bind="c.mark(item)" :size="twoLines ? 'lg' : 'md'" />
                  <div class="min-w-0">
                    <div class="truncate text-base-medium text-ink-gray-9">{{ text(c, item) }}</div>
                    <div v-if="c.sub" class="mt-1 truncate text-sm text-ink-gray-6">{{ c.sub(item) }}</div>
                  </div>
                </div>
                <Status v-else-if="c.type === 'status'" :label="text(c, item)" :tone="c.tone?.(item)" />
                <Status v-else-if="c.type === 'stage'" ring :label="text(c, item)" :tone="c.tone?.(item) ?? groups?.find((g) => g.value === item[c.key])?.tone" />
                <Priority v-else-if="c.type === 'priority' && item[c.key]" :label="text(c, item)" />
                <span v-else-if="c.type === 'tags'" class="flex min-w-0 items-center gap-1"><Tag v-for="t in (item[c.key] ?? []).slice(0, 2)" :key="t" size="sm" :label="t" /><Tag v-if="item[c.key]?.length > 2" class="!shrink-0" size="sm" :label="`+${item[c.key].length - 2}`" /></span>
                <span v-else-if="c.type === 'person' && !item[c.key]" class="flex items-center gap-2 text-base text-ink-gray-5"><span class="grid size-5 place-items-center rounded-full border border-dashed border-outline-gray-4"><span class="lucide-user size-3" aria-hidden="true" /></span>Unassigned</span>
                <Tag v-else-if="c.type === 'tag' && item[c.key]" size="sm" :label="text(c, item)" :tone="c.tone?.(item)" />
                <People v-else-if="c.type === 'people'" :names="item[c.key] ?? []" />
                <span v-else-if="(c.type === 'person' || c.type === 'company') && item[c.key]" class="flex min-w-0 items-center gap-2 text-base text-ink-gray-8">
                  <Mark :person="c.type === 'person' ? item[c.key] : undefined" :company="c.type === 'company' ? item[c.key] : undefined" size="sm" />
                  <span class="truncate">{{ item[c.key] }}</span>
                </span>
                <span v-else-if="c.type === 'progress' && !missing(item[c.key])" class="flex w-full items-center gap-3">
                  <Progress :value="c.max ? (item[c.key] / (c.max(item) || 1)) * 100 : item[c.key]" size="md" class="flex-1" /><span class="shrink-0 text-end text-sm tabular-nums text-ink-gray-6" :style="{ width: figures(c) }">{{ progress(c, item) }}</span>
                </span>
                <span v-else class="flex min-w-0 items-center gap-2 text-base" :class="[isRight(c) && 'tabular-nums', INKS[c.tone?.(item) ?? ''] ?? 'text-ink-gray-7']">
                  <span v-if="iconOf(c, item)" :class="iconOf(c, item)" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
                  <span class="truncate">{{ text(c, item) }}</span>
                </span>
              </slot>
            </ListCell>
            <ListCell v-if="$slots.actions" class="justify-end max-md:hidden" @click="keepClick"><div data-row-actions class="flex w-max items-center gap-2"><slot name="actions" :row="item" /></div></ListCell>
          </ListRow>
        </ListRows>
      </ListGroup>
    </List>
    <slot v-if="!rows.length && !loading" name="empty" />
    <!-- What to do with the ticked rows floats over the foot of the list. -->
    <div v-if="selectable && selection.length" class="sticky bottom-4 z-20 mx-auto mt-4 flex w-max items-center gap-2 rounded-5 border border-outline-gray-1 bg-surface-elevation-2 py-1.5 ps-3.5 pe-1.5 shadow-lg">
      <span class="me-2 text-base tabular-nums text-ink-gray-8">{{ selection.length }} selected</span><slot name="selected" :ids="selection" /><Button variant="ghost" icon="lucide-x" label="Clear" @click="selection = []" />
    </div>
  </div>
</template>
