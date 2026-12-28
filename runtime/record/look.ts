// What a page looks like, as a number: two drawings of a page with one number are the same to the eye. It is read off the
// elements and not off a still, so it leaves out what differs from one drawing to the next and nobody sees: the ids a
// library makes up as it goes, what holds nothing (the frame of a closed dialog), and what is there but cannot be seen.
import { gone } from '../variants/shows'
import { NAV } from './sitemap'

const SKIP = new Set(['SCRIPT', 'STYLE', 'LINK', 'NOSCRIPT', 'TEMPLATE'])

// What frappe-ui's Dialog leaves on the page while it is closed: its frame.
const FRAME = '.dialog-scroll-container.pointer-events-none'

// `bars`: with the app's own navigation, sidebar and top bar.
export function signature(bars = true): number {
  let h = 2166136261
  const add = (s: string) => {
    for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619)
    h = Math.imul(h ^ 31, 16777619)
  }
  const walk = (e: Element) => {
    if (SKIP.has(e.tagName) || (!bars && (e.matches(NAV) || isTopBar(e))) || (e.matches(FRAME) && !e.textContent!.trim()) || gone(e)) return
    add(e.tagName)
    for (const a of ['class', 'style', 'src', 'd', 'href', 'placeholder']) add(e.getAttribute(a) ?? '')
    // A switch shows it by this alone. A button with a menu to it looks like one without.
    const state = e.getAttribute('data-state')
    add(state === 'closed' ? '' : (state ?? ''))
    if (e instanceof HTMLInputElement || e instanceof HTMLTextAreaElement || e instanceof HTMLSelectElement) add(`${e.value}|${(e as HTMLInputElement).checked}`)
    if (e instanceof HTMLCanvasElement) add(drawing(e))
    for (const kid of e.childNodes) {
      // Vue marks where a list begins and ends with a text of nothing.
      if (kid.nodeType === 3 && kid.nodeValue) add(kid.nodeValue)
      else if (kid.nodeType === 1) walk(kid as Element)
    }
  }
  add(document.documentElement.getAttribute('data-theme') ?? '')
  for (const e of document.body.children) walk(e)
  return h >>> 0
}

// By its shape, as not every one is a <header>: along the top of the window, most of it wide and no higher than a bar is.
function isTopBar(e: Element) {
  const r = e.getBoundingClientRect()
  return r.top > -1 && r.top < 1 && r.height > 0 && r.height <= 80 && r.width > innerWidth / 2
}

function drawing(c: HTMLCanvasElement) {
  try {
    return c.width && c.height ? c.toDataURL('image/webp', 0.3) : ''
  } catch {
    return ''
  }
}
