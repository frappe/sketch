<script setup lang="ts">
/**
 * The inside of a phone's bottom sheet: its pages, of which the last one shows, and the way back from it.
 *
 * Going in or back slides the sheet to its new height, and coming back is to where the reader was: the same scroll
 * position, with focus on what they had pressed. The pages under the top one stay mounted, so nothing typed is lost.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import type { Sheet } from './sheet'

const props = defineProps<{ sheet: Sheet }>()

const EASE = { duration: 260, easing: 'cubic-bezier(0.32, 0.72, 0, 1)' }
const SIDEWAYS = 20
/** Less than this is a browser's bar coming or going, not a keyboard. */
const KEYBOARD_FROM = 100

const root = ref<HTMLElement | null>(null)
const top = computed(() => props.sheet.pages.at(-1))
const back = computed(() => top.value?.back())
const surface = () => root.value?.closest<HTMLElement>('[data-slot="content"]') ?? null
const scroller = () => root.value?.parentElement ?? null

/** What was pressed to open the next page. An item of a menu goes with its menu, so for that one it is the menu's button. */
function pressed(): HTMLElement | null {
  const active = document.activeElement
  const menu = active?.closest('[role="menu"]')?.getAttribute('aria-labelledby')
  const element = menu ? document.getElementById(menu) : active
  return element instanceof HTMLElement ? element : null
}

watch(top, async (now, was) => {
  const sheet = surface()
  const scroll = scroller()
  if (!now || !was || !sheet || !scroll) return
  const height = sheet.offsetHeight
  const inward = props.sheet.pages.includes(was)
  if (inward) Object.assign(was, { scrollTop: scroll.scrollTop, pressed: pressed() })

  await nextTick()
  if (top.value !== now || !root.value) return
  scroll.scrollTop = inward ? 0 : now.scrollTop
  // Unless the page put it somewhere itself: a field to type in.
  if (!now.host?.contains(document.activeElement)) {
    const target = inward ? root.value.querySelector<HTMLElement>('[data-sheet-back]') : now.pressed
    ;(target?.checkVisibility?.() ? target : sheet).focus({ preventScroll: true })
  }
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
  sheet.animate([{ transform: `translateY(${sheet.offsetHeight - height}px)` }, { transform: 'none' }], EASE)
  now.host?.animate(
    [{ opacity: 0, transform: `translateX(${inward ? SIDEWAYS : -SIDEWAYS}px)` }, { opacity: 1, transform: 'none' }],
    EASE,
  )
})

/** A phone's keyboard covers the bottom of the page without making it shorter, so the sheet stands on top of it. */
function clearKeyboard(): void {
  const view = window.visualViewport
  const sheet = surface()
  const scroll = scroller()
  if (!view || !sheet || !scroll) return
  const covered = Math.round(window.innerHeight - view.height - view.offsetTop)
  // Zoomed in, the numbers say how much of the page is on screen, not where a keyboard is.
  const up = covered > KEYBOARD_FROM && view.scale < 1.05
  sheet.toggleAttribute('data-keyboard', up)
  sheet.style.bottom = up ? `${covered}px` : ''
  sheet.style.minHeight = up ? '0' : ''
  sheet.style.maxHeight = up ? `${Math.round(view.height * 0.96)}px` : ''
  // The buttons stand at the bottom of the sheet, so a field has to clear them too.
  const buttons = top.value?.host?.querySelector<HTMLElement>('.sheet-actions')
  scroll.style.scrollPaddingBottom = up ? `${buttons?.offsetHeight ?? 0}px` : ''
  if (!up) return
  const field = document.activeElement
  if (scroll.contains(field)) field?.scrollIntoView({ block: 'nearest' })
}

/**
 * BottomSheet takes a press anywhere on it for the start of a drag, until it hears the button let go. It never does when
 * the press opened a list: by then the list is over the sheet, and hears it instead. The sheet would follow the mouse with
 * no button down, so a release anywhere else is passed on to it.
 */
function dropDrag({ pointerType, target }: PointerEvent): void {
  const sheet = surface()
  if (pointerType === 'touch' || sheet?.contains(target as Node)) return
  sheet?.dispatchEvent(new PointerEvent('pointercancel', { pointerType }))
}

onMounted(() => {
  // The title is BottomSheet's own, and a long one must clear the Back button.
  surface()?.setAttribute('data-sheet-pages', '')
  window.visualViewport?.addEventListener('resize', clearKeyboard)
  window.visualViewport?.addEventListener('scroll', clearKeyboard)
  document.addEventListener('pointerup', dropDrag, true)
})
onBeforeUnmount(() => {
  window.visualViewport?.removeEventListener('resize', clearKeyboard)
  window.visualViewport?.removeEventListener('scroll', clearKeyboard)
  document.removeEventListener('pointerup', dropDrag, true)
})
</script>

<template>
  <div ref="root" class="overflow-x-clip">
    <!-- Placed on the sheet, beside its title: nothing between the two is positioned, so it stays when the page scrolls. -->
    <Button
      v-if="back"
      class="!absolute left-2 top-6 !size-11"
      data-sheet-back
      :disabled="!top?.dismissible()"
      icon="lucide-chevron-left"
      label="Back"
      size="lg"
      variant="ghost"
      @click="back?.()"
    />
    <div v-for="page in sheet.pages" v-show="page === top" :key="page.id" :ref="page.drawn" />
  </div>
</template>

<style>
/* Never shorter than half the screen: a short page keeps its controls up where a thumb rests, off the bottom edge. */
[data-sheet-pages] {
  min-height: 50dvh;
}

[data-sheet-pages] h2 {
  overflow-wrap: anywhere;
  padding-inline: 3.5rem;
  text-wrap: balance;
}

/* A Dialog's row of buttons, stood on its end: the last one, the main action, comes first. */
.sheet-actions > div {
  display: flex;
  flex-direction: column-reverse;
  flex-wrap: nowrap;
  gap: 0.5rem;
}
.sheet-actions > div button {
  border-radius: 0.75rem;
  font-size: 1rem;
  height: 2.75rem;
  width: 100%;
}
/* Two that share a row share its width, and a label is never cut. */
.sheet-actions > div > div button {
  flex: 1 1 0;
  min-width: max-content;
}
/* On top of the keyboard there is no finger to make room for, and little room at all. */
[data-keyboard] .sheet-actions {
  padding-bottom: 0.75rem;
}

/* Fields as tall as a thumb wants. iOS zooms the page in on one with smaller text, and the sheet with it. */
[data-sheet-pages] :is(input:not([type='checkbox'], [type='radio']), textarea) {
  font-size: 16px;
}
[data-sheet-pages] input:not([type='checkbox'], [type='radio']) {
  height: 2.5rem;
}

/* While a sheet is up, and until a toast that came with it has gone (toastPlace.ts): off the buttons, at the top. */
@media (max-width: 639.98px) {
  html[data-toasts-on-top] [data-sonner-toaster] {
    bottom: auto !important;
    top: calc(env(safe-area-inset-top) + 0.75rem) !important;
  }
  html[data-toasts-on-top] [data-sonner-toast] {
    bottom: auto !important;
    top: 0 !important;
    --lift: 1 !important;
  }
  html[data-toasts-on-top] [data-sonner-toast][data-mounted='false'] {
    --y: translateY(-100%) !important;
  }
}

/* A button inside a page keeps its size and takes a thumb's press from just above and below it. No weight of its own,
   so a button that is placed or drawn otherwise stays so. */
:where([data-sheet-pages] button) {
  position: relative;
}
:where([data-sheet-pages] button)::after {
  content: '';
  inset: -8px 0;
  position: absolute;
}
</style>
