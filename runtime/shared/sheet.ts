// The bottom sheet on a phone's screen and the pages in it. AppDialog.vue puts them there, SheetPages.vue draws them.
//
// There is one sheet at a time. The first dialog to open brings it up; every one that opens over it is a page in it,
// so a phone never shows two sheets on top of each other.
import { shallowReactive, shallowRef } from 'vue'
import { liftToasts, lowerToasts } from './toastPlace'

export interface SheetPage {
  id: number
  title: () => string
  /** False while the page is at work: then neither Back nor a swipe leaves it. */
  dismissible: () => boolean
  /** Asks the dialog's owner to close it. */
  close: () => void
  /** What Back does, when there is a way back. */
  back: () => (() => void) | undefined
  /** Where the dialog draws itself, once the sheet has drawn the page (`drawn`, one function for the page's life). */
  host: HTMLElement | null
  drawn: (element: unknown) => void
  /** How far the reader had scrolled, and what they pressed, when the next page opened. */
  scrollTop: number
  pressed: HTMLElement | null
}

export interface Sheet {
  id: number
  open: boolean
  pages: SheetPage[]
}

const current = shallowRef<Sheet | null>(null)
let ids = 0

/** What the sheet is drawn in, where that is not the page itself: the Viewer shell's own layer (Toolbar.vue). */
export const sheetHost = shallowRef<HTMLElement | null>(null)

/** A page on the sheet that is up, or on a new one. */
export function openPage(asks: Pick<SheetPage, 'title' | 'dismissible' | 'close' | 'back'>): { sheet: Sheet; page: SheetPage } {
  current.value ??= shallowReactive({ id: ++ids, open: true, pages: shallowReactive<SheetPage[]>([]) })
  const sheet = current.value
  liftToasts()
  const drawn = (element: unknown) => void (page.host = element as HTMLElement | null)
  const page = shallowReactive<SheetPage>({ ...asks, id: ++ids, host: null, drawn, scrollTop: 0, pressed: null })
  sheet.pages.push(page)
  return { sheet, page }
}

/** Takes one page off, the top one or one under it. */
export function dropPage(sheet: Sheet, page: SheetPage): void {
  const at = sheet.pages.indexOf(page)
  if (at >= 0) sheet.pages.splice(at, 1)
}

/**
 * Slides the sheet away, and tells every dialog in it but the one that asked. The pages stay in it until it is gone, so
 * what slides away is what was on screen. A dialog that opens meanwhile gets a sheet of its own.
 */
export function closeSheet(sheet: Sheet, asker?: SheetPage): void {
  if (!sheet.open) return
  abandonSheet(sheet)
  for (const page of [...sheet.pages].reverse()) if (page !== asker) page.close()
}

/** No longer the sheet dialogs open in. Nobody is told: past a phone's width its dialogs go on as dialogs. */
export function abandonSheet(sheet: Sheet): void {
  sheet.open = false
  if (current.value !== sheet) return
  current.value = null
  lowerToasts()
}

/** Whether the last press was on a toast. It is outside every dialog, and must not close one. */
let onToast = false
document.addEventListener(
  'pointerdown',
  (event) => (onToast = event.target instanceof Element && Boolean(event.target.closest('[data-sonner-toaster]'))),
  true,
)
document.addEventListener('keydown', () => (onToast = false), true)

export const pressedToast = () => onToast
