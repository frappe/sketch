// Whether an option is a card by itself, so that the canvas shows it with no box of its own round it. The canvas has another
// colour than the page, so nothing of the page may be needed to see where such a card ends.
import { inDark } from './capture'
import type { Rect4 } from './types'
import { sleep, type Env } from './worlds'

// On the element of a still that is drawn with the colour of the page under it, inside its corners (checkd/record-lib.mjs).
const FILL = 'data-map-fill'

// The corners of one that is, else null.
export async function cardOf(own: Element[], env: Env): Promise<Rect4 | null> {
  if (own.length !== 1) return null
  if (edged(own[0])) return cornersOf(own[0])
  // A picture has no size and nothing in it until it is there, and may be another one in dark.
  const there = () => {
    const [first, ...more] = own[0].localName === 'img' ? [own[0]] : own[0].querySelectorAll('img')
    return first && !more.length ? (first as HTMLImageElement).decode().catch(() => {}) : null
  }
  await there()
  const nest = nestOf(own[0])
  const e = nest[nest.length - 1]
  // Asked in both themes, and only one that is a card in each is: it looks the same kind of thing in light and in dark.
  // One that only has the one theme is on both canvases.
  const only = env.themed === null
  // An edge that is cut off is none.
  const whole = sameBox(e, own[0])
  if (!standsOut(e, whole, only ? CANVAS : CANVAS.slice(0, 1))) return null
  if (!only && !(await inDark(env, () => standsOut(e, whole, CANVAS.slice(1)), () => sleep(0).then(there)))) return null
  e.setAttribute(FILL, '')
  // What is round it may be what cuts its corners.
  const all = nest.filter((o) => o === e || cuts(getComputedStyle(o))).map(cornersOf)
  return [0, 1, 2, 3].map((i) => Math.max(...all.map((corners) => corners[i]))) as Rect4
}

const SIDES = ['Top', 'Right', 'Bottom', 'Left'] as const
const clear = (c: string) => c === 'transparent' || /(^rgba\(.*,|\/)\s*0(\.0+)?\s*\)$/.test(c)
// A computed colour that lets something through is an rgba() or has a slash.
const solid = (c: string) => !/^rgba|\//.test(c)
const bordered = (css: CSSStyleDeclaration, side: (typeof SIDES)[number]) => !/none|hidden/.test(css[`border${side}Style`]) && parseFloat(css[`border${side}Width`]) > 0 && !clear(css[`border${side}Color`])

// A background of its own and some edge to it, a visible border or a shadow.
function edged(e: Element) {
  const css = getComputedStyle(e)
  return !clear(css.backgroundColor) && (SIDES.some((side) => bordered(css, side)) || css.boxShadow !== 'none')
}

const cuts = (css: CSSStyleDeclaration) => css.overflowX !== 'visible' && css.overflowY !== 'visible'
// How far each side of the one is outside the other.
function past(a: Element, b: Element) {
  const [p, q] = [a, b].map((o) => o.getBoundingClientRect())
  return [q.left - p.left, q.top - p.top, p.right - q.right, p.bottom - q.bottom]
}
const sameBox = (a: Element, b: Element) => past(a, b).every((n) => Math.abs(n) < 1)

// It, and what it only wraps while it shows nothing itself: one thing, as large as it is or cut off at its sides.
function nestOf(e: Element): Element[] {
  const [css, kid] = [getComputedStyle(e), e.firstElementChild]
  if (e.childElementCount !== 1 || paints(css) || SIDES.some((side) => bordered(css, side))) return [e]
  return [e, ...(sameBox(kid!, e) || (cuts(css) && past(kid!, e).every((n) => n > -1)) ? nestOf(kid!) : [])]
}
const paints = (css: CSSStyleDeclaration) => !clear(css.backgroundColor) || css.backgroundImage !== 'none'

// By an edge all round it, or by a fill of its own that is not the colour of the page.
function standsOut(e: Element, whole: boolean, canvases: Colour[]) {
  const css = getComputedStyle(e)
  if (/padding|content|text/.test(css.backgroundClip) || Number(css.opacity) < 1) return false
  const behind = behindOf(e)
  // Over a picture there is no one colour to draw under it, so then it is only a card with nothing to see through.
  if (!behind && !solid(css.backgroundColor)) return false
  const seen = (c: string) => !clear(c) && (!behind || differ(onto(behind, c), behind))
  // A fill alone has to be another colour than the canvas too, or nobody sees where it ends there.
  const seenThere = (c: string) => seen(c) && canvases.every((canvas) => differ(onto(behind ?? WHITE, c), canvas))
  return (whole && ringed(css, seen)) || filled(css, seenThere) || (e instanceof HTMLImageElement && css.objectFit !== 'contain' && pictured(e))
}

type Seen = (colour: string) => boolean
// Commas between things, and not in one.
const split = (list: string) => list.split(/,\s*(?![^(]*\))/)
// A border on each side, an outline at its edge, or a shadow as sharp as one.
function ringed(css: CSSStyleDeclaration, seen: Seen) {
  if (SIDES.every((side) => bordered(css, side) && seen(css[`border${side}Color`]))) return true
  const [wide, away] = [parseFloat(css.outlineWidth), parseFloat(css.outlineOffset)]
  if (!/none|hidden|auto/.test(css.outlineStyle) && wide > 0 && away <= 0 && away >= -wide && seen(css.outlineColor)) return true
  return split(css.boxShadow).some((shadow) => {
    const ring = /^(.+\)) 0px 0px 0px ([\d.]+)px( inset)?$/.exec(shadow)
    return !!ring && parseFloat(ring[2]) > 0 && seen(ring[1])
  })
}
// A colour, a gradient with a colour in it that shows, or a picture that covers it.
const COLOURS = /(?:rgb|rgba|hsl|hsla|color|oklab|oklch|lab|lch)\([^()]*\)/g
function filled(css: CSSStyleDeclaration, seen: Seen) {
  if (seen(css.backgroundColor)) return true
  const sizes = split(css.backgroundSize)
  return css.backgroundImage !== 'none' && layers(css.backgroundImage).some((layer, i) => {
    const size = sizes[i % sizes.length]
    if (layer.startsWith('url(')) return /^(cover|100%( 100%)?)$/.test(size)
    return /^(cover|auto|100%( 100%)?)$/.test(size) && (layer.match(COLOURS) ?? []).some(seen)
  })
}
// A picture with nothing to see through, as a logo has. One of another site cannot be looked at.
function pictured(img: HTMLImageElement) {
  const [n, all] = [8, brush(8)]
  try {
    all.drawImage(img, 0, 0, n, n)
    return all.getImageData(0, 0, n, n).data.every((v, i) => i % 4 !== 3 || v > 250)
  } catch {
    return false
  }
}
// A gradient has brackets in its brackets.
function layers(images: string) {
  let deep = 0
  let from = 0
  const all: string[] = []
  ;[...images, ','].forEach((c, i, { length }) => {
    if (c === '(') deep++
    if (c === ')') deep--
    if (c !== ',' || (deep && i < length - 1)) return
    all.push(images.slice(from, i).trim())
    from = i + 1
  })
  return all
}

// ---- What it lies on
// The colour right behind it on the page, through all that lets some of it through, or null when that is not one plain colour:
// a picture, a gradient, or something else that is there.
type Colour = Uint8ClampedArray | number[]
const WHITE = [255, 255, 255]
// The canvas in light and in dark (runtime/map/look.ts).
const CANVAS = [[248, 248, 248], [23, 23, 23]]
const PICTURE = /^(img|svg|video|canvas|iframe)$/i
function behindOf(e: Element): Colour | null {
  const at = e.getBoundingClientRect()
  const under: string[] = []
  let on = e.parentElement
  for (; on; on = on.parentElement) {
    const css = getComputedStyle(on)
    if (css.backgroundImage !== 'none' || Number(css.opacity) < 1 || drawnBy(on, '::before') || drawnBy(on, '::after')) return null
    if (clear(css.backgroundColor)) continue
    const r = on.getBoundingClientRect()
    const page = on === document.body || on === document.documentElement
    if (!page && (r.left > at.left + 1 || r.top > at.top + 1 || r.right < at.right - 1 || r.bottom < at.bottom - 1)) return null
    under.unshift(css.backgroundColor)
    if (solid(css.backgroundColor)) break
  }
  for (const o of (on ?? document.documentElement).querySelectorAll('*')) {
    if (o.contains(e) || e.contains(o)) continue
    const r = o.getBoundingClientRect()
    if (Math.min(r.right, at.right) - Math.max(r.left, at.left) <= 1 || Math.min(r.bottom, at.bottom) - Math.max(r.top, at.top) <= 1) continue
    const css = getComputedStyle(o)
    const below = o.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING || Number(css.zIndex) < 0
    if (below && (PICTURE.test(o.localName) || paints(css)) && o.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return null
  }
  return onto(WHITE, ...under)
}
// More than a line of it.
function drawnBy(e: Element, pseudo: string) {
  const css = getComputedStyle(e, pseudo)
  return !/^(none|normal)$/.test(css.content) && paints(css) && Math.min(parseFloat(css.width), parseFloat(css.height)) > 4
}

// Colours over each other, as they come out.
const brush = (n: number) => Object.assign(document.createElement('canvas'), { width: n, height: n }).getContext('2d', { willReadFrequently: true })!
let dot: CanvasRenderingContext2D | null = null
function onto(first: Colour, ...colours: string[]): Colour {
  dot ??= brush(1)
  for (const c of [`rgb(${first[0]} ${first[1]} ${first[2]})`, ...colours]) {
    dot.fillStyle = c
    dot.fillRect(0, 0, 1, 1)
  }
  return dot.getImageData(0, 0, 1, 1).data
}
// Less is not seen as another colour: the lightest gray of frappe-ui is 5 from the page in dark.
const differ = (a: Colour, b: Colour) => [0, 1, 2].some((i) => Math.abs(a[i] - b[i]) > 3)

function cornersOf(e: Element): Rect4 {
  const css = getComputedStyle(e)
  const { width: w, height: h } = e.getBoundingClientRect()
  const [a, b, c, d] = (['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'] as const).map((corner) => {
    const r = css[`border${corner}Radius`]
    return /^[\d.]+%/.test(r) ? (parseFloat(r) * w) / 100 : parseFloat(r)
  })
  // Two that are larger together than their side are drawn smaller, as a pill's are.
  const fit = Math.min(1, w / (a + b), h / (b + c), w / (c + d), h / (d + a))
  return [a, b, c, d].map((r) => Math.round(r * fit)) as Rect4
}
