import { nextTick } from 'vue'

const inMenu = () => document.activeElement?.closest('[role="menu"]')

/** What has the focus. A row of a menu goes with its menu, so for that one it is the menu's button. */
export function pressed(): HTMLElement | null {
  const menu = inMenu()?.getAttribute('aria-labelledby')
  const element = menu ? document.getElementById(menu) : document.activeElement
  return element instanceof HTMLElement ? element : null
}

/** The menu closes a moment after its row is pressed, and holds the focus until then. */
const TICKS = 10

/**
 * Opens a dialog, which hands the focus back to what had it when it closes. From a row of a menu, the row has gone by
 * then, so the menu's button has the focus first. `AppDialog.vue` and `ask.ts` do this for every dialog.
 */
export function openFromMenu(open: () => void): void {
  if (inMenu()) void leaveMenu().then(open)
  else open()
}

async function leaveMenu(): Promise<void> {
  const button = pressed()
  for (let n = 0; n < TICKS && document.activeElement !== button; n++) {
    await nextTick()
    button?.focus({ preventScroll: true })
  }
}
