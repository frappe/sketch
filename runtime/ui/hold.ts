const HOLD = 400
const DRIFT = 10

/** Listeners for a phone's tab bar: holding the current tab calls `open`. A tap, a drag or a hold on another tab is left
    alone. `click` goes on in the capture phase. */
export function holdCurrentTab(open: () => void) {
  let timer = 0
  let from = { x: 0, y: 0 }
  let held = false
  const current = (e: Event) => (e.target as Element).closest('[data-slot=mobile-nav-item][data-state=active]')
  const stop = () => clearTimeout(timer)
  return {
    press: {
      pointerdown(e: PointerEvent) {
        stop()
        held = false
        if (!e.isPrimary || e.button || !current(e)) return
        from = { x: e.clientX, y: e.clientY }
        timer = window.setTimeout(() => {
          held = true
          open()
        }, HOLD)
      },
      pointermove: (e: PointerEvent) => { if (Math.hypot(e.clientX - from.x, e.clientY - from.y) > DRIFT) stop() },
      pointerup: stop,
      pointercancel: stop,
      pointerleave: stop,
      // The phone's own menu for a held link would cover the sheet.
      contextmenu: (e: Event) => { if (current(e)) e.preventDefault() },
    },
    // Lifting the finger after a hold is not a tap: it must not change the page.
    click(e: MouseEvent) {
      if (!held) return
      held = false
      e.preventDefault()
      e.stopPropagation()
    },
  }
}
