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

// Scrolls what it is in so that the top of it is `top` from the window's.
export function scrollTo(els: Element[], top: number) {
  const box = boxOf(els)
  const e = els.find((o) => boxesOf(o).length)
  if (!box || !e) return
  let by = box[1] - top
  for (let a = e.parentElement; a && Math.abs(by) > 1; a = a.parentElement) {
    if (a !== document.scrollingElement && !/auto|scroll/.test(getComputedStyle(a).overflowY)) continue
    const was = a.scrollTop
    a.scrollTop += by
    by -= a.scrollTop - was
  }
}

// The one box all options are compared in: what any of them takes. Where none takes any, or all are alike in their own box,
// what they change elsewhere on the page (variants/zoom.ts).
export function partOf(boxes: Rect4[], paints: Paint[]): Rect4 | null {
  const cut = (x0: number, y0: number, x1: number, y1: number): Rect4 | null => {
    const [l, t, r, b] = [Math.max(0, x0), Math.max(0, y0), Math.min(innerWidth, x1), Math.min(innerHeight, y1)]
    return r - l < 4 || b - t < 4 || isWhole(r - l, b - t) ? null : [l, t, r - l, b - t]
  }
  const zoom = paints.length > 1 && zoomOf(paints, paints[0])
  if (zoom) {
    const page = document.documentElement.getBoundingClientRect()
    return cut(zoom.x, zoom.y + page.top, zoom.x + zoom.w, zoom.y + page.top + zoom.h)
  }
  if (!boxes.length) return null
  return cut(Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[0] + b[2])), Math.max(...boxes.map((b) => b[1] + b[3])))
}
