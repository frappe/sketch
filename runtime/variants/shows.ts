// What a person can see of the page, for the recorder: a sheet that waits under the edge of the window, a menu at no
// opacity and a folded section are all on the page and have a box, and show nothing.

// One without a box of its own (display: contents) shows when something in it does.
export const shows = (e: Element): boolean => (e.getClientRects().length > 0 && !hidden(e)) || [...e.children].some(shows)

const hidden = (e: Element) => {
  for (let a: Element | null = e; a; a = a.parentElement) if (gone(a)) return true
  return false
}

// By itself or by where it is, whatever is around it. What can be scrolled to is not gone.
export function gone(e: Element): boolean {
  const cs = getComputedStyle(e)
  if (cs.display === 'none' || cs.visibility !== 'visible' || cs.opacity === '0') return true
  const r = e.getBoundingClientRect()
  if (!r.width || !r.height) return false
  for (let a = e; ; a = a.parentElement!) {
    if (a === document.body || !a.parentElement) return false
    if (getComputedStyle(a).position === 'fixed') return outside(r, { left: 0, top: 0, right: innerWidth, bottom: innerHeight })
    const { overflowX, overflowY } = getComputedStyle(a.parentElement)
    if (/auto|scroll/.test(overflowX + overflowY)) return false
    if (/hidden|clip/.test(overflowX + overflowY) && outside(r, a.parentElement.getBoundingClientRect())) return true
  }
}

type Sides = Pick<DOMRect, 'left' | 'top' | 'right' | 'bottom'>
const outside = (r: Sides, box: Sides) => r.right <= box.left || r.left >= box.right || r.bottom <= box.top || r.top >= box.bottom
