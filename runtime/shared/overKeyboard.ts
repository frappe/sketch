// A phone's keyboard covers the bottom of the page without making it shorter, so what stands there and has a field in it
// stands on top of the keyboard instead. The keyboard is measured here once, for everyone.
import { reactive, readonly, watch } from 'vue'

/** Less than this is a browser's bar coming or going, not a keyboard. */
const KEYBOARD_FROM = 100

/** How much of the window the keyboard covers, 0 while it is down, and the height that is left to see. */
const measured = reactive({ covers: 0, room: window.innerHeight })
export const keyboard = readonly(measured)

function measure(): void {
  const view = window.visualViewport
  const covers = view ? Math.round(window.innerHeight - view.height - view.offsetTop) : 0
  // Zoomed in, the numbers say how much of the page is on screen, not where a keyboard is.
  const up = view && covers > KEYBOARD_FROM && view.scale < 1.05
  Object.assign(measured, up ? { covers, room: view.height } : { covers: 0, room: window.innerHeight })
}
measure()
window.addEventListener('resize', measure)
window.visualViewport?.addEventListener('resize', measure)
window.visualViewport?.addEventListener('scroll', measure)

/**
 * `surface` is BottomSheet's own `[data-slot="content"]`. While the keyboard is up it carries `data-keyboard`, and
 * `--sheet-room` is the height that is left to see. `moved` hears each change.
 */
export function useOverKeyboard(surface: () => HTMLElement | null, moved?: (up: boolean) => void): void {
  watch(measured, ({ covers, room }) => {
    const sheet = surface()
    if (!sheet) return
    const up = covers > 0
    sheet.toggleAttribute('data-keyboard', up)
    sheet.style.bottom = up ? `${covers}px` : ''
    sheet.style.minHeight = up ? '0' : ''
    sheet.style.maxHeight = up ? `${Math.round(room * 0.96)}px` : ''
    sheet.style.setProperty('--sheet-room', up ? `${Math.round(room)}px` : null)
    moved?.(up)
  })
}
