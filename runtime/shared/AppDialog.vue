<script setup lang="ts">
/**
 * Every dialog in Sketch: frappe-ui's Dialog, and on a phone its BottomSheet.
 *
 * It takes what Dialog takes (`v-model:open`, `title`, `message`, `actions`, `size`, `dismissible`, `@after-leave`, the
 * default and `#actions` slots), so a dialog moves over by changing the component's name. From 640px up it is that
 * Dialog and nothing else.
 *
 * On a phone:
 * - The title is the sheet's own, from `title`. A `#title` slot, `icon`, `theme`, `size` and `position` are the
 *   Dialog's alone.
 * - One that opens while a sheet is up becomes a page inside it, with a Back button. No caller asks for that.
 * - The buttons are full width at the bottom, in one row's order from right to left: the main action, last in a
 *   Dialog, is on top. A row of two inside them stays a row.
 * - `back` is a step back inside the dialog itself, on the same Back button, and none while it is undefined. With
 *   `showCloseButton` false there is no way back to the page before.
 * - It is at least half the screen high (`SheetPages.vue`), with space under what comes last.
 * - `dismissible` false holds the whole sheet: no Back, no swipe, no tap outside. `busy` (it is sending, or deleting)
 *   does the same on a phone alone, where a stray swipe is easy.
 * - The browser's Back does what the Back button does, and closes the sheet where there is none (`backCloses.ts`).
 *
 * Opened from a row of a menu, it hands the focus back to the menu's button (`fromMenu.ts`). No caller asks for that.
 *
 * A question asked from code (`dialog.confirm`) goes through `ask.ts`.
 */
import { computed, nextTick, onBeforeUnmount, reactive, ref, shallowRef, watch } from 'vue'
import { BottomSheet, Button, Dialog, providePortalTarget, usePortalTarget } from 'frappe-ui'
import type { DialogAction } from 'frappe-ui'
import SheetPages from './SheetPages.vue'
import { useBackCloses } from './backCloses'
import { openFromMenu } from './fromMenu'
import { phone } from './phone'
import { abandonSheet, closeSheet, dropPage, openPage, pressedToast, sheetHost } from './sheet'
import type { Sheet, SheetPage } from './sheet'

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    open?: boolean
    title?: string
    message?: string
    actions?: DialogAction[]
    dismissible?: boolean
    showCloseButton?: boolean
    busy?: boolean
    back?: () => void
  }>(),
  { dismissible: true, showCloseButton: true },
)
const emit = defineEmits<{ 'update:open': [value: boolean]; 'after-leave': [] }>()

const close = () => emit('update:open', false)

/** Whether it is drawn: `open`, and from a row of a menu a moment later, so that the focus can come back to the menu's button. */
const shown = ref(false)
watch(
  () => props.open,
  (open) => (open ? openFromMenu(() => (shown.value = props.open)) : (shown.value = false)),
  { immediate: true, flush: 'sync' },
)

const inherited = usePortalTarget()
providePortalTarget(() => (phone.value && sheetHost.value) || inherited.value)

const place = shallowRef<{ sheet: Sheet; page: SheetPage } | null>(null)
/** The first page's dialog is the one that draws the sheet. */
const sheet = computed(() => (place.value?.sheet.pages[0] === place.value?.page ? place.value?.sheet : undefined))
const host = computed(() => place.value?.page.host)

function enter(): void {
  // Opened again while its last sheet was still sliding away.
  place.value?.sheet.pages.splice(0)
  place.value = openPage({
    title: () => props.title ?? '',
    dismissible: () => props.dismissible && !props.busy,
    close,
    back: () => props.back ?? (props.showCloseButton && !sheet.value ? close : undefined),
  })
}

/** Its owner closed it, or it is a Dialog now. The first page takes the sheet with it. */
function leave(): void {
  const from = place.value
  if (!from) return
  if (!phone.value) {
    abandonSheet(from.sheet)
    place.value = null
  } else if (sheet.value) {
    closeSheet(from.sheet, from.page)
  } else if (from.sheet.open) {
    dropPage(from.sheet, from.page)
    place.value = null
    emit('after-leave')
  }
}

watch(
  () => shown.value && phone.value,
  (up) => (up ? enter() : leave()),
  { immediate: true },
)
// The sheet is gone, and every page with it.
watch(
  () => place.value?.sheet.pages.length,
  (length) => {
    if (length !== 0) return
    place.value = null
    emit('after-leave')
    // Its owner never lets it close, and the sheet it was a page of went with another dialog.
    void nextTick(() => shown.value && phone.value && !place.value && enter())
  },
)
onBeforeUnmount(() => {
  // With nothing left to draw it, the sheet has no way to say that it is gone.
  const drawn = sheet.value
  leave()
  drawn?.pages.splice(0)
})

/** One that cannot be dismissed when it opens has no part in Back, which leaves the page as ever. */
const backCloses = ref(false)
watch(
  () => [shown.value && phone.value, props.dismissible],
  ([up, can]) => (backCloses.value = up && (backCloses.value || can)),
  { immediate: true },
)
useBackCloses(
  () => backCloses.value,
  () => {
    const from = place.value
    if (!from?.page.dismissible()) return
    const back = from.page.back()
    if (back) back()
    else closeSheet(from.sheet)
  },
)

function dismissed(opened: boolean): void {
  if (!opened && place.value && !pressedToast()) closeSheet(place.value.sheet)
}

/** `actions` as buttons that spin while their work runs, as Dialog draws them. */
const buttons = computed(() =>
  (props.actions ?? []).map((action) => {
    const button = reactive({
      ...action,
      loading: false,
      onClick: async () => {
        if (!action.onClick) return close()
        button.loading = true
        try {
          await action.onClick({ close })
        } finally {
          button.loading = false
        }
      },
    })
    return button
  }),
)
</script>

<template>
  <Dialog
    v-if="!phone"
    v-bind="$attrs"
    :actions="actions"
    :dismissible="dismissible"
    :message="message"
    :open="shown"
    :show-close-button="showCloseButton"
    :title="title"
    @after-leave="emit('after-leave')"
    @update:open="emit('update:open', $event)"
  >
    <template v-for="(_, name) in $slots" #[name]="scope" :key="name"><slot :name="name" v-bind="scope" /></template>
  </Dialog>

  <template v-else>
    <BottomSheet
      v-if="sheet"
      :key="sheet.id"
      :dismissible="sheet.pages.every((page) => page.dismissible())"
      :open="sheet.open"
      :title="sheet.pages.at(-1)?.title()"
      @after-leave="sheet.pages.splice(0)"
      @update:open="dismissed"
    >
      <SheetPages :sheet="sheet" />
    </BottomSheet>

    <Teleport v-if="host" :to="host">
      <!-- What comes last stands clear of the screen's edge, for the finger. -->
      <div class="px-5 pt-2" :class="$slots.actions || buttons.length ? 'pb-5' : 'pb-[calc(2.5rem+env(safe-area-inset-bottom))]'">
        <slot :close="close">
          <p v-if="message" class="text-p-base text-ink-gray-7">{{ message }}</p>
        </slot>
      </div>
      <div
        v-if="$slots.actions || buttons.length"
        class="sheet-actions sticky bottom-0 bg-surface-base px-5 pb-[calc(2rem+env(safe-area-inset-bottom))] pt-1"
        data-slot="actions"
      >
        <slot :actions="buttons" :close="close" name="actions">
          <div><Button v-for="button in buttons" :key="button.label" v-bind="button" /></div>
        </slot>
      </div>
    </Teleport>
  </template>
</template>
