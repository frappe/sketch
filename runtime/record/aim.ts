// Where on the page the next thing is pressed: the map lights that place up on the picture taken before it. Called when
// the page still looks like that picture.
import { fieldNow, find, norm, openerNow, shown, visible } from './act'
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
  // Each edge to the pixel it is painted on. A width rounded by itself can end one further.
  const [x, y] = [Math.round(at.x), Math.round(at.y)]
  const [w, h] = [Math.round(at.x + at.w) - x, Math.round(at.y + at.h) - y]
  return { spot: { x, y, w, h, r: Math.round(Math.min(parseFloat(getComputedStyle(e).borderTopLeftRadius) || 4, h / 2)) }, moved }
}
