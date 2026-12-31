// A phone's keyboard covers the bottom of the page without making it shorter, so a bottom sheet with a field in it
// stands on top of the keyboard instead.
import { onBeforeUnmount, onMounted } from 'vue'

/** Less than this is a browser's bar coming or going, not a keyboard. */
const KEYBOARD_FROM = 100

/**
 * `surface` is BottomSheet's own `[data-slot="content"]`. While the keyboard is up it carries `data-keyboard`, and
 * `--sheet-room` is the height that is left to see. `moved` hears each change.
 */
export function useOverKeyboard(surface: () => HTMLElement | null, moved?: (up: boolean) => void): void {
  function clear(): void {
    const view = window.visualViewport
    const sheet = surface()
    if (!view || !sheet) return
    const covered = Math.round(window.innerHeight - view.height - view.offsetTop)
    // Zoomed in, the numbers say how much of the page is on screen, not where a keyboard is.
    const up = covered > KEYBOARD_FROM && view.scale < 1.05
    sheet.toggleAttribute('data-keyboard', up)
    sheet.style.bottom = up ? `${covered}px` : ''
    sheet.style.minHeight = up ? '0' : ''
    sheet.style.maxHeight = up ? `${Math.round(view.height * 0.96)}px` : ''
    sheet.style.setProperty('--sheet-room', up ? `${Math.round(view.height)}px` : null)
    moved?.(up)
  }
  onMounted(() => {
    window.visualViewport?.addEventListener('resize', clear)
    window.visualViewport?.addEventListener('scroll', clear)
  })
  onBeforeUnmount(() => {
    window.visualViewport?.removeEventListener('resize', clear)
    window.visualViewport?.removeEventListener('scroll', clear)
  })
}
