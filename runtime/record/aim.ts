// Where on the page the next thing is pressed: the map lights that place up on the picture taken before it. Called when
// the page still looks like that picture.
import { fieldNow, find, norm, openerNow, visible } from './act'
import type { Do, Spot } from './types'

function chooser(near: string, nth: number): HTMLElement | null {
  // The file input itself is never seen: what a person presses is the button beside it.
  const files = [...document.querySelectorAll<HTMLInputElement>('input[type=file]')]
  const want = norm(near)
  const input = files.filter((i) => want && norm(i.parentElement?.parentElement?.innerText ?? '').includes(want))[nth] ?? files[nth]
  for (let a = input?.parentElement, n = 0; a && a !== document.body && n < 8; a = a.parentElement, n++) {
    const b = [...a.querySelectorAll<HTMLElement>('button,label,[role=button]')].find(visible)
    if (b) return b
  }
  return null
}

function target(a: Do): HTMLElement | null {
  const nth = ('nth' in a && a.nth) || 0
  if ('click' in a) return find(a.click, nth)
  if ('open' in a) return openerNow(a.open, nth)
  if ('type' in a) return fieldNow(a.into, nth)
  if ('write' in a) return [...document.querySelectorAll<HTMLElement>('[contenteditable=true],[contenteditable=""]')].filter(visible)[nth] ?? null
  if ('upload' in a) return chooser(a.upload, nth)
  if ('go' in a) return [...document.querySelectorAll<HTMLElement>('a[href]')].find((l) => visible(l) && l.getAttribute('href')!.replace(/^.*#/, '') === a.go) ?? null
  return null
}

// The part of it that shows: what it is scrolled in, and the page, cut it off.
function shown(e: HTMLElement) {
  const r = e.getBoundingClientRect()
  let [x0, y0, x1, y1] = [Math.max(0, r.left), Math.max(0, r.top), Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)]
  for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
    const c = getComputedStyle(a)
    if (!/auto|scroll|hidden|clip/.test(c.overflowX + c.overflowY)) continue
    const b = a.getBoundingClientRect()
    ;[x0, y0, x1, y1] = [Math.max(x0, b.left), Math.max(y0, b.top), Math.min(x1, b.right), Math.min(y1, b.bottom)]
  }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0, cut: x1 - x0 < Math.min(r.width, innerWidth / 2) * 0.9 || y1 - y0 < Math.min(r.height, innerHeight / 2) * 0.9 }
}

// `moved`: it was out of sight, and the page was scrolled to it. The picture before is then taken again.
export function aim(list: Do[]): { spot?: Spot; moved: boolean } {
  const first = list.find((a) => !('wait' in a) && !('scroll' in a) && !('press' in a))
  const e = first && target(first)
  if (!e) return { moved: false }
  let at = shown(e)
  const moved = at.cut
  if (moved) {
    e.scrollIntoView({ block: 'center', inline: 'nearest' })
    at = shown(e)
  }
  if (at.w < 4 || at.h < 4) return { moved }
  const [x, y, w, h] = [at.x, at.y, at.w, at.h].map(Math.round)
  return { spot: { x, y, w, h, r: Math.round(Math.min(parseFloat(getComputedStyle(e).borderTopLeftRadius) || 4, h / 2)) }, moved }
}
