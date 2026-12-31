import { nextTick } from 'vue'

/** What has the focus. A row of a menu goes with its menu, so for that one it is the menu's button. */
export function pressed(): HTMLElement | null {
  const active = document.activeElement
  const menu = active?.closest('[role="menu"]')?.getAttribute('aria-labelledby')
  const element = menu ? document.getElementById(menu) : active
  return element instanceof HTMLElement ? element : null
}

/** The menu closes a moment after its row is pressed, and holds the focus until then. */
const TICKS = 10

/**
 * Opens a dialog from a row of a menu. A dialog hands the focus back to what had it, and the row has gone by then, so
 * the menu's button has it first.
 */
export async function fromMenu(open: () => void): Promise<void> {
  const button = pressed()
  for (let n = 0; n < TICKS && document.activeElement !== button; n++) {
    await nextTick()
    button?.focus({ preventScroll: true })
  }
  open()
}
