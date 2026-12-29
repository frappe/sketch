// Where toasts stand while a bottom sheet is up on a phone: at the top of the screen, clear of the sheet's buttons. The
// rest is CSS (SheetPages.vue), so it holds for every toaster, the app's and the Viewer shell's.
const MARK = 'data-toasts-on-top'
const shown = () => [...document.querySelectorAll('[data-sonner-toast]')]

/** The toasts that were up before the sheet. One of those may never go by itself. */
let earlier: Element[] = []
let waiting: MutationObserver | null = null

export function liftToasts(): void {
  waiting?.disconnect()
  if (document.documentElement.hasAttribute(MARK)) return
  earlier = shown()
  document.documentElement.setAttribute(MARK, '')
}

function settle(): void {
  if (shown().some((one) => !earlier.includes(one))) return
  waiting?.disconnect()
  document.documentElement.removeAttribute(MARK)
}

/** The sheet is on its way out. A toast that came while it was up is read where it is, and only then is it over. */
export function lowerToasts(): void {
  waiting ??= new MutationObserver(settle)
  waiting.observe(document.body, { childList: true, subtree: true })
  settle()
}
