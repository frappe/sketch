// Where on the page a set of options is, in the window's own pixels.
import { zoomOf, type Paint } from '../variants/zoom'
import type { Rect4 } from './types'

// One that covers more of the window than this is the page.
const WHOLE = 0.45
export const isWhole = (w: number, h: number) => w * h > WHOLE * innerWidth * innerHeight

type Side = { left: number; top: number; right: number; bottom: number }
export function boxOf(els: Element[]): Rect4 | null {
  const rects = els.flatMap(boxesOf)
  if (!rects.length) return null
  const [x, y] = [Math.min(...rects.map((r) => r.left)), Math.min(...rects.map((r) => r.top))]
  return [Math.floor(x), Math.floor(y), Math.ceil(Math.max(...rects.map((r) => r.right)) - x), Math.ceil(Math.max(...rects.map((r) => r.bottom)) - y)]
}

// One without a box of its own (display: contents) is as large as what is in it.
function boxesOf(e: Element): Side[] {
  const r = e.getBoundingClientRect()
  return r.width && r.height ? [r] : [...e.children].flatMap(boxesOf)
}

// The corners of a set that draws its own card, else null: one element with a background of its own and an edge to it, a
// visible border or a shadow.
const clear = (c: string) => c === 'transparent' || /(^rgba\(.*,|\/)\s*0(\.0+)?\s*\)$/.test(c)
export function cardOf(els: Element[]): Rect4 | null {
  if (els.length !== 1) return null
  const css = getComputedStyle(els[0])
  if (clear(css.backgroundColor)) return null
  const edged = (['Top', 'Right', 'Bottom', 'Left'] as const).some((side) => !/none|hidden/.test(css[`border${side}Style`]) && parseFloat(css[`border${side}Width`]) > 0 && !clear(css[`border${side}Color`]))
  if (!edged && css.boxShadow === 'none') return null
  const { width: w, height: h } = els[0].getBoundingClientRect()
  const [a, b, c, d] = (['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'] as const).map((corner) => {
    const r = css[`border${corner}Radius`]
    return /^[\d.]+%/.test(r) ? (parseFloat(r) * w) / 100 : parseFloat(r)
  })
  // Two that are larger together than their side are drawn smaller, as a pill's are.
  const fit = Math.min(1, w / (a + b), h / (b + c), w / (c + d), h / (d + a))
  return [a, b, c, d].map((r) => Math.round(r * fit)) as Rect4
}

// Scrolls what it is in so that the top of it is `top` from the window's, or at the top of what scrolls where that is lower.
export function scrollTo(els: Element[], top: number) {
  const box = boxOf(els)
  const e = els.find((o) => boxesOf(o).length)
  if (!box || !e) return
  let [y, by] = [box[1], box[1] - top]
  for (let a = e.parentElement; a && Math.abs(by) > 1; a = a.parentElement) {
    if (a !== document.scrollingElement && !/auto|scroll/.test(getComputedStyle(a).overflowY)) continue
    const was = a.scrollTop
    const edge = a === document.scrollingElement ? 0 : a.getBoundingClientRect().top
    a.scrollTop += Math.min(by, Math.max(0, y - edge))
    by -= a.scrollTop - was
    y -= a.scrollTop - was
  }
}

// Where the options are on their pictures. `own`: each has a box of its own, and `part` is as large as the largest of them.
// Else they share one: what they change around the set (variants/zoom.ts) or, with an option that shows nothing, all the
// room any of them takes. `part` is null when the set is the page.
export type Parts = { part: Rect4 | null; own: (Rect4 | null)[] | null }
export function partsOf(boxes: (Rect4 | null)[], paints: Paint[]): Parts {
  const zoom = paints.length > 1 && zoomOf(paints, paints[0])
  if (zoom) {
    const page = document.documentElement.getBoundingClientRect()
    return { part: partial(inWindow([zoom.x, zoom.y + page.top, zoom.w, zoom.h])), own: null }
  }
  const own = boxes.map((b) => b && inWindow(b))
  const there = own.flatMap((b) => (b ? [b] : []))
  if (!there.length) return { part: null, own: null }
  const [x, y] = [Math.min(...there.map((b) => b[0])), Math.min(...there.map((b) => b[1]))]
  if (there.length < own.length)
    return { part: partial([x, y, Math.max(...there.map((b) => b[0] + b[2])) - x, Math.max(...there.map((b) => b[1] + b[3])) - y]), own: null }
  const part = partial([there[0][0], there[0][1], Math.max(...there.map((b) => b[2])), Math.max(...there.map((b) => b[3]))])
  return { part, own: part && own }
}
const partial = (b: Rect4 | null) => (b && !isWhole(b[2], b[3]) ? b : null)
function inWindow([x, y, w, h]: Rect4): Rect4 | null {
  const [l, t, r, b] = [Math.max(0, x), Math.max(0, y), Math.min(innerWidth, x + w), Math.min(innerHeight, y + h)]
  return r - l < 4 || b - t < 4 ? null : [l, t, r - l, b - t]
}
