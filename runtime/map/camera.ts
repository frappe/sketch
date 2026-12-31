// Where the canvas is: plain numbers applied straight to the page, so a pan or a zoom never draws a tile again. Each view
// and each flow keeps the place it was left at, and nothing moves unless the person moves it: when the window or the panel
// changes, the zoom and the middle of the free canvas stay.
import { computed, nextTick, reactive, shallowReactive, shallowRef, watch, type ObjectDirective } from 'vue'
import { PATHS_FROM, TILE_W, TYPE, U_FLOW, U_MAP, namesFit, union, worldFont, type Layout, type Placed, type Rect } from './layout'
import { flowBounds, flowLevel, flowRoom } from './flow'
import { inset, leaveSheet, pickedFlow, pickedSet, pickedStates, selectTile, setView, state } from './store'

const MAX_ZOOM = 2.5
const EASE = 'cubic-bezier(0.2, 0.8, 0.2, 1)'
const GLIDE_MS = 320
// The bar of the view controls and how far it stands from the edges of the window (ViewControls.vue).
const EDGE = 16
const BAR_H = 38

const v = { x: 0, y: 0, k: 1, w: innerWidth, h: innerHeight }
let U = U_MAP
export const layout = shallowRef<Layout | null>(null)
export const view = reactive({
	zoom: 100,
	// Panned or zoomed right now, until a moment after the last step.
	moving: false,
	// Whether the addresses are drawn under the names, and how much of a flow's words is (flow.ts `flowLevel`).
	paths: false,
	flowLevel: 2,
	// Which words of Variants and States have room: the names of tiles go first, then the counts, the screens' names last.
	words: true,
	counts: true,
	names: true,
	// An area of the map was zoomed to by its title: Esc goes back to where the canvas was.
	inArea: false,
})
// What has to know the scale of the canvas is told at each step, without a render.
type Follower = (k: number) => void
const followers = new Set<Follower>()
export function follow(f: Follower) {
	followers.add(f)
	f(v.k)
	return () => followers.delete(f)
}
// And what stands at a place on the canvas without being in its world (TalkLayer.vue) is told of every move.
const movers = new Set<() => void>()
export function onMove(f: () => void) {
	movers.add(f)
	return () => movers.delete(f)
}
// `v-sized`: styles that hold their size on screen as the canvas zooms, worked out from its scale. They are written straight
// onto the element. A variable on the world has the browser style all of it again at each step, which is too slow for a map
// of 39 screens. Never with a transition on the same style: it would start again at each step.
type Sized = (k: number) => Partial<Record<'width' | 'height' | 'maxWidth' | 'flex' | 'inset' | 'top' | 'bottom' | 'marginLeft' | 'paddingTop' | 'transform' | 'opacity' | 'borderRadius' | 'boxShadow' | 'strokeWidth', string>>
type Styled = HTMLElement | SVGElement
// `key`: the tile it is on, or the first one under it when it is a name over some (`data-head-of`), looked up when it is first
// needed. The rest have ''.
const sized = new Map<Styled, { value: Sized; key?: string }>()
function size(el: Styled, { value }: { value: Sized }) {
	sized.set(el, { value })
	Object.assign(el.style, value(v.k))
}
export const vSized: ObjectDirective<Styled, Sized> = {
	created: size,
	updated: size,
	beforeUnmount: (el) => void sized.delete(el),
}
// All of them take longer than a frame on a slow machine. While it is zoomed only what is in the window is sized, and when
// that is still a lot (zoomed far out) each step does a share, in turn, so a size is a step or two behind (three at most).
// All are right when it stops.
const SHARE = 60
let turn = 0
let behind = false
let sizedAt = 0
function sizeAll() {
	behind = false
	sizedAt = v.k
	for (const [el, { value }] of sized) Object.assign(el.style, value(v.k))
}
function sizeSome() {
	behind = true
	const shows = new Map<string, boolean>([['', true]])
	const seen: [Styled, Sized][] = []
	for (const [el, s] of sized) {
		if (s.key === undefined) {
			const at = el.closest<HTMLElement>('[data-tile-id], [data-head-of]')?.dataset
			s.key = at?.tileId ?? at?.headOf ?? ''
		}
		if (!shows.has(s.key)) shows.set(s.key, !!layout.value?.tiles.has(s.key) && awayFrom(s.key) < 0.15)
		if (shows.get(s.key)) seen.push([el, s.value])
	}
	const share = Math.min(seen.length, Math.max(SHARE, Math.ceil(seen.length / 4)))
	for (let n = 0; n < share; n++) {
		const [el, value] = seen[turn++ % seen.length]
		Object.assign(el.style, value(v.k))
	}
}

// ---- The place of each view
const slot = computed(() => {
	if (state.view === 'flows') return `flows ${pickedFlow.value?.id ?? ''}`
	if (state.view === 'variants') return `variants ${pickedSet.value?.id ?? ''}`
	return state.view === 'states' ? `states ${pickedStates.value?.screen.id ?? ''}` : 'screens'
})
// Where each was left: its zoom, and the point of the canvas in the middle of the free area.
const places = new Map<string, { x: number; y: number; k: number }>()
let current = ''
// The room the map is packed into is what was free when it was first opened, in steps of 40px. Only "Fit all" packs it
// again, so no tile ever moves to another place under the person.
type Box = { w: number; h: number }
function freeBox(): Box {
	const a = freeArea()
	return { w: Math.max(240, Math.round((a.r - a.l) / 40) * 40), h: Math.max(240, Math.round((a.b - a.t) / 40) * 40) }
}
export const packBox = shallowRef<Box>({ w: 920, h: 680 })
function pack() {
	const box = freeBox()
	if (box.w !== packBox.value.w || box.h !== packBox.value.h) packBox.value = box
}

// The free area of the canvas: clear of the rail, the panel and the view controls.
function freeArea() {
	const l = inset.value + 32
	return { l, t: 16, r: Math.max(l + 100, v.w - 32), b: Math.max(160, v.h - EDGE * 2 - BAR_H) }
}
function middle() {
	const a = freeArea()
	return { x: (a.l + a.r) / 2, y: (a.t + a.b) / 2 }
}
const worldAt = (p: { x: number; y: number }) => ({ x: (p.x - v.x) / v.k, y: (p.y - v.y) / v.k })
// Puts a point of the canvas in the middle of the free area.
function centreOn(p: { x: number; y: number }, k: number) {
	const m = middle()
	Object.assign(v, { k, x: m.x - p.x * k, y: m.y - p.y * k })
}

// ---- Applying it
let worldEl: HTMLElement | null = null
let dotsEl: HTMLElement | null = null
// The sizes of a flow, and what changes rarely, are variables on the world.
const vars = new Map<string, string>()
function setVar(name: string, value: string | number) {
	const text = String(value)
	if (vars.get(name) === text) return
	vars.set(name, text)
	worldEl!.style.setProperty(name, text)
}
export function mountCanvas(world: HTMLElement, dots: HTMLElement, w: number, h: number) {
	worldEl = world
	dotsEl = dots
	Object.assign(v, { w, h })
	pack()
}

let movingTimer: ReturnType<typeof setTimeout>
let layerTimer: ReturnType<typeof setTimeout>
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches
function apply(animate: boolean, zooming = false) {
	if (!worldEl || !dotsEl) return
	const glide = animate && !calm()
	view.moving = true
	clearTimeout(movingTimer)
	movingTimer = setTimeout(
		() => {
			view.moving = false
			if (behind) sizeAll()
		},
		glide ? GLIDE_MS + 60 : 160,
	)
	// While it is dragged or zoomed the world is a layer of its own, moved as a picture by the graphics card. A moment after
	// the last step the layer is let go, and the tiles are drawn again, sharp, at the new scale.
	if (!glide) {
		worldEl.style.willChange = 'transform'
		clearTimeout(layerTimer)
		layerTimer = setTimeout(() => worldEl && (worldEl.style.willChange = ''), 160)
	}
	worldEl.style.transition = glide ? `transform ${GLIDE_MS}ms ${EASE}` : 'none'
	worldEl.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.k})`

	// Whether there is room for the names of the map. They fade, but not hundreds at once: each would be a layer of its own.
	setVar('--fade', (layout.value?.tiles.size ?? 0) > 80 ? '0ms' : '120ms')
	setVar('--names', namesFit(layout.value?.cellW ?? 0, v.k) ? 1 : 0)
	view.paths = v.k / U >= PATHS_FROM
	// In a flow: 1px on screen (--inv), the words, and the room they take above and under a tile and from one row to the next.
	const flow = layout.value?.flow
	if (flow) {
		const room = flowRoom(flow, v.k)
		view.flowLevel = flowLevel(flow, v.k)
		setVar('--inv', 1 / v.k)
		setVar('--title', `${worldFont(TYPE.title, v.k)}px`)
		setVar('--body', `${worldFont(TYPE.body, v.k)}px`)
		setVar('--small', `${worldFont(TYPE.small, v.k)}px`)
		setVar('--above', `${room.above}px`)
		setVar('--below', `${room.below}px`)
		setVar('--pitch', `${room.pitch}px`)
	}

	const wrap = layout.value?.wrap
	if (wrap) {
		const by = v.k / wrap.openK
		const large = TILE_W * v.k >= 200
		view.words = by >= 0.79 || large
		view.counts = by >= 0.6 || large
		view.names = by >= 0.26
	}

	let step = (24 * v.k) / U
	while (step < 14) step *= 2
	dotsEl.style.transition = glide ? `background-position ${GLIDE_MS}ms ${EASE}, background-size ${GLIDE_MS}ms ${EASE}` : 'none'
	dotsEl.style.backgroundSize = `${step}px ${step}px`
	dotsEl.style.backgroundPosition = `${v.x % step}px ${v.y % step}px`

	if (zooming) sizeSome()
	else if (behind || v.k !== sizedAt) sizeAll()
	for (const f of followers) f(v.k)
	for (const f of movers) f()
	lookAround()
	if (current) places.set(current, { ...worldAt(middle()), k: v.k })
	view.zoom = Math.round((v.k / U) * 100)
}

// The window or the panel changed: the zoom stays, and so does what is in the middle of the free area.
let seen = middle()
function keepMiddle(animate: boolean) {
	const at = worldAt(seen)
	seen = middle()
	if (!layout.value) return
	centreOn(at, v.k)
	apply(animate)
}
export function setViewport(w: number, h: number) {
	if (w === v.w && h === v.h) return
	Object.assign(v, { w, h })
	keepMiddle(false)
}
// Right away, not at the next render: a view that opens together with the panel is placed beside it, never under it.
watch(inset, () => keepMiddle(true), { flush: 'sync' })

// ---- Fitting
const boundsAt = (l: Layout, k: number) => {
	const a = freeArea()
	return l.flow ? flowBounds(l.flow, k, (a.r - a.l) / k) : l.bounds
}
// The biggest scale at which all of it is in the free area, and never past 100%. A flow is as tall as its words are at that
// scale, so it is searched for.
function fitK(l: Layout) {
	const a = freeArea()
	const fits = (k: number) => {
		const b = boundsAt(l, k)
		return b.w * k <= a.r - a.l + 0.5 && b.h * k <= a.b - a.t
	}
	// One set, or one screen's states, opens as large as it fits.
	const most = Math.max(U, l.wrap?.openK ?? 0)
	if (fits(most)) return most
	let lo = 0.001
	let hi = most
	for (let i = 0; i < 24; i++) {
		const k = (lo + hi) / 2
		if (fits(k)) lo = k
		else hi = k
	}
	return lo
}
// As far out as it takes to see all of it.
const minK = () => (layout.value ? Math.min(0.9 * U, Math.max(layout.value.wrap?.minK ?? 0, fitK(layout.value))) : 0.1)
const clampK = (k: number) => Math.min(MAX_ZOOM * U, Math.max(minK(), k))
const centreOf = (b: Rect) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 })

function fitWhole(l: Layout, animate: boolean) {
	const k = fitK(l)
	if (l.wrap?.minK && k < l.wrap.minK) return fromTop(l, l.wrap.minK, animate)
	centreOn(centreOf(boundsAt(l, k)), k)
	apply(animate)
}
// Its first row at the top of the free area, and centred there when it is narrower.
function fromTop(l: Layout, k: number, animate: boolean) {
	const a = freeArea()
	const b = l.bounds
	Object.assign(v, { k, x: Math.max(a.l, (a.l + a.r - b.w * k) / 2) - b.x * k, y: Math.max(a.t, (a.t + a.b - b.h * k) / 2) - b.y * k })
	apply(animate)
}
// A search leaves few tiles, packed for a closer look than there may be now. False when it is close enough already.
export function comeCloser() {
	const l = layout.value
	if (!l?.wrap || v.k >= l.wrap.openK * 0.9) return false
	fromTop(l, l.wrap.openK, true)
	return true
}
// A flow opens whole when it can still be read then (from 40%). A longer one opens at half size, on its first step.
function openFlow(l: Layout) {
	if (fitK(l) >= 0.4 * U) return fitWhole(l, false)
	const a = freeArea()
	const k = 0.5 * U
	const b = boundsAt(l, k)
	Object.assign(v, { k, x: a.l - b.x * k, y: a.t + Math.max(0, a.b - a.t - b.h * k) / 2 - b.y * k })
	apply(false)
}
// Someone who comes from a page of the prototype has its screen in the middle, at full size or as wide as a phone allows. The
// first screen hangs over all the others, so it stands at the top. A map that is that large as a whole is left whole.
export function openAt(key: string, first: boolean) {
	const cell = placed(key)?.cell
	const l = layout.value
	if (!cell || !l) return
	const a = freeArea()
	const k = Math.min(U, (a.r - a.l) / cell.w)
	if (fitK(l) >= k) return
	centreOn(centreOf(cell), k)
	if (first) v.y = a.t - l.bounds.y * k
	apply(false)
}
// Everything in view, packed again into the room there is now. The new packing is drawn first, then fitted.
export async function fitAll() {
	view.inArea = false
	pack()
	await nextTick()
	if (layout.value) fitWhole(layout.value, true)
}

// The layout to show. The first time it is fitted; after that it is where it was left.
export function enterLayout(l: Layout) {
	if (layout.value !== l) lookedFrom = null
	layout.value = l
	U = l.kind === 'map' ? U_MAP : U_FLOW
	if (l.kind === 'empty') {
		current = ''
		view.zoom = 100
		return
	}
	if (current === slot.value) return apply(false)
	current = slot.value
	view.inArea = false
	seen = middle()
	const place = places.get(current)
	if (place) {
		centreOn(place, place.k)
		apply(false)
	} else if (l.kind === 'flow') openFlow(l)
	else if (l.wrap) fromTop(l, l.wrap.openK, false)
	else fitWhole(l, false)
}

// ---- Moving
export function panBy(dx: number, dy: number) {
	v.x += dx
	v.y += dy
	apply(false)
}
function zoomAround(p: { x: number; y: number }, k: number) {
	const at = worldAt(p)
	Object.assign(v, { k, x: p.x - at.x * k, y: p.y - at.y * k })
}
export function zoomAt(x: number, y: number, factor: number) {
	zoomAround({ x, y }, clampK(v.k * factor))
	apply(false, true)
}
function zoomStep(factor: number) {
	const l = layout.value
	if (!l) return
	const k = clampK(v.k * factor)
	// All the way out is the whole of it, centred.
	if (factor < 1 && k <= minK() * 1.001) return fitWhole(l, true)
	// Around what is selected, when that is in sight: it was selected to be looked at.
	const b = state.selected ? placed(state.selected)?.body : undefined
	const at = b && { x: (b.x + b.w / 2) * v.k + v.x, y: (b.y + b.h / 2) * v.k + v.y }
	const a = freeArea()
	zoomAround(at && at.x > a.l && at.x < a.r && at.y > a.t && at.y < a.b ? at : middle(), k)
	apply(true)
}
const STEP = 1.3
export const zoomIn = () => zoomStep(STEP)
export const zoomOut = () => zoomStep(1 / STEP)
// To a size, 1 for 100%, around the same thing as a step.
export const zoomTo = (size: number) => zoomStep((size * U) / v.k)
// A tile as large as it is at 100%, or as fits. Esc goes back, as from an area.
export function zoomToTile(key: string) {
	const cell = placed(key)?.cell
	if (cell) zoomToArea(union([cell], 24))
}
let before = { x: 0, y: 0, k: 1 }
export function zoomToArea(b: Rect) {
	if (!view.inArea) before = { x: v.x, y: v.y, k: v.k }
	view.inArea = true
	const a = freeArea()
	centreOn(centreOf(b), clampK(Math.min(U, (a.r - a.l) / b.w, (a.b - a.t) / b.h)))
	apply(true)
}
export function leaveArea() {
	view.inArea = false
	Object.assign(v, before)
	apply(true)
}

// ---- Tiles
// Where a tile really is: a row of a flow sits lower the more room the words take.
function placed(key: string): Placed | null {
	const l = layout.value
	const t = l?.tiles.get(key)
	const row = l?.flow?.row.get(key)
	if (!t || !row) return t ?? null
	const y = row * flowRoom(l!.flow!, v.k).pitch
	return { ...t, body: { ...t.body, y }, cell: { ...t.cell, y } }
}
// A place on a tile, on the screen: where a box beside it stands.
export function pointOn(key: string, fx: number, fy: number): { x: number; y: number } | null {
	const b = placed(key)?.body
	return b ? { x: (b.x + b.w * fx) * v.k + v.x, y: (b.y + b.h * fy) * v.k + v.y } : null
}
// Where a tile is on a canvas drawn at scale k.
export const bodyAt = (key: string, k: number): Rect | null => {
	const l = layout.value
	const b = l?.tiles.get(key)?.body
	const row = l?.flow?.row.get(key)
	return b && row ? { ...b, y: row * flowRoom(l!.flow!, k).pitch } : (b ?? null)
}
// Brings a tile into view by moving the canvas as little as it takes. `far`: only when less than half of it shows.
export function showTile(key: string, far = false) {
	const b = placed(key)?.body
	if (!b) return
	const a = freeArea()
	const [x, y, w, h] = [b.x * v.k + v.x, b.y * v.k + v.y, b.w * v.k, b.h * v.k]
	if (far && x + w / 2 > a.l && x + w / 2 < v.w && y + h / 2 > 0 && y + h / 2 < v.h) return
	const by = (at: number, size: number, lo: number, hi: number) => {
		if (size > hi - lo) return (lo + hi - size) / 2 - at
		return at < lo ? lo - at : at + size > hi ? hi - at - size : 0
	}
	const dx = by(x, w, a.l, a.r)
	const dy = by(y, h, a.t + 24, a.b)
	if (!dx && !dy) return
	v.x += dx
	v.y += dy
	apply(true)
}
// Brings a tile of an overview into view at the zoom there is, only when it is not all in view: its section starts where the
// free canvas does, and the tile is in the middle from top to bottom, but never past the edge of what there is.
export function bringTile(key: string, now = false) {
	const l = layout.value
	const b = placed(key)?.body
	if (!l || !b) return
	const { k } = v
	const a = freeArea()
	const [x, y, w, h] = [b.x * k + v.x, b.y * k + v.y, b.w * k, b.h * k]
	if (x >= a.l - 1 && x + w <= a.r + 1 && y >= a.t && y + h <= a.b) return
	const row = l.wrap?.rows.find((r) => b.y >= r.y - 1 && b.y < r.bottom && b.x >= r.x - 1 && b.x < r.x + r.w)
	const within = (is: number, at: number, start: number, size: number, lo: number, hi: number) => (size * k <= hi - lo ? is : Math.min(lo - start * k, Math.max(at, hi - (start + size) * k)))
	v.x = within(v.x, a.l - (row?.x ?? 0) * k, l.bounds.x, l.bounds.w, a.l, a.r)
	v.y = within(v.y, (a.t + a.b - h) / 2 - b.y * k, l.bounds.y, l.bounds.h, a.t, a.b)
	apply(!now)
}
// From the panel: the tile in the middle, at 100% or as much closer as the canvas already is, but never wider than the
// free canvas, so the whole page shows on a phone.
export async function pickScreen(id: string) {
	leaveSheet()
	setView('screens')
	await nextTick()
	const cell = placed(id)?.cell
	if (!cell) return
	view.inArea = false
	selectTile(id)
	const a = freeArea()
	centreOn(centreOf(cell), clampK(Math.min(Math.max(v.k, U), (a.r - a.l) / cell.w)))
	apply(true)
}
// The one tile Tab stops on; the arrow keys go on from there.
export const tabStop = computed(() => {
	const tiles = layout.value?.tiles
	return state.selected && tiles?.has(state.selected) ? state.selected : (tiles?.keys().next().value ?? null)
})
// The nearest tile in a direction: what is ahead counts once, what is off to the side counts more.
export function nextTile(from: string | null, dx: number, dy: number): string | null {
	const start = from && placed(from)
	// The tops of a row are in line, and its tiles can be of any height.
	const spot = (b: Rect) => ({ x: b.x + b.w / 2, y: b.y + (start ? 0 : b.h / 2) })
	const at = start ? spot(start.body) : worldAt(middle())
	let best: string | null = null
	let least = Infinity
	for (const key of layout.value?.tiles.keys() ?? []) {
		if (key === from) continue
		const p = spot(placed(key)!.body)
		const ahead = (p.x - at.x) * dx + (p.y - at.y) * dy
		if (start && ahead < 1) continue
		const aside = Math.abs((p.x - at.x) * dy) + Math.abs((p.y - at.y) * dx)
		const cost = start ? ahead + aside * 2.5 : Math.hypot(p.x - at.x, p.y - at.y)
		if (cost < least) {
			least = cost
			best = key
		}
	}
	return best
}

// The tiles that are drawn, of the views with hundreds of them: the ones in the window and half a window around it. A browser
// sorts all there is to paint at every step, so what is far away costs as much as what is seen. It is worked out again only
// when the canvas has moved a good part of a window. The first ones are there at once and the others come a few a frame,
// those in the window first; what is left far behind goes when the canvas rests. A tile that is not drawn is still there for
// the keyboard and for a click.
export const near = shallowReactive(new Set<string>())
let lookedFrom: { x: number; y: number; k: number } | null = null
let coming: string[] = []
let pumping = 0
// How far a tile is from the window, in windows: 0 when it shows.
function awayFrom(key: string) {
	const b = placed(key)!.body
	const [x, y] = [b.x * v.k + v.x, b.y * v.k + v.y]
	return Math.max(0, (-x - b.w * v.k) / v.w, (x - v.w) / v.w, (-y - b.h * v.k) / v.h, (y - v.h) / v.h)
}
function lookAround() {
	const l = layout.value
	if (!l || l.kind === 'flow') return
	const from = lookedFrom
	if (from && Math.abs(from.x - v.x) < v.w * 0.15 && Math.abs(from.y - v.y) < v.h * 0.15 && Math.abs(Math.log(v.k / from.k)) < 0.15) return
	lookedFrom = { x: v.x, y: v.y, k: v.k }
	const away = [...l.tiles.keys()].filter((key) => !near.has(key)).map((key) => [key, awayFrom(key)] as const)
	coming = away.filter(([, by]) => by < 0.5).sort((a, b) => a[1] - b[1]).map(([key]) => key)
	if (!from) for (const [key, by] of away) if (!by) near.add(key)
	if (coming.length && !pumping) pumping = requestAnimationFrame(bringSome)
}
function bringSome() {
	for (const key of coming.splice(0, view.moving ? 8 : 24)) near.add(key)
	pumping = coming.length ? requestAnimationFrame(bringSome) : 0
}
watch(
	() => view.moving,
	(moving) => {
		if (!moving && layout.value) for (const key of near) if (!layout.value.tiles.has(key) || awayFrom(key) > 1) near.delete(key)
	},
)

// The tiles that show the page itself (Copy.vue): in the window, and wider than the small picture is sharp for. One that is
// far out of the window, or small again, lets go of it, and so do the furthest when there are too many: each is a document
// of its own. Worked out when the canvas has come to rest.
const SHARP_FROM = 600
const MOST_SHARP = 32
export const sharp = shallowRef(new Set<string>())
watch(
	() => view.moving,
	(moving) => {
		if (moving) return
		const found: [string, number][] = []
		for (const key of layout.value?.tiles.keys() ?? []) {
			const b = placed(key)!.body
			const had = sharp.value.has(key)
			if (b.w * v.k * devicePixelRatio < SHARP_FROM * (had ? 0.85 : 1)) {
				// The tiles of a map or a flow are all as wide.
				if (!layout.value!.wrap) break
				continue
			}
			const [x, y] = [b.x * v.k + v.x, b.y * v.k + v.y]
			const away = Math.max(-x - b.w * v.k, x - v.w, -y - b.h * v.k, y - v.h)
			if (away < (had ? v.w : 0)) found.push([key, away])
		}
		const next = new Set(found.sort((a, b) => a[1] - b[1]).slice(0, MOST_SHARP).map(([key]) => key))
		if (next.size !== sharp.value.size || [...next].some((key) => !sharp.value.has(key))) sharp.value = next
	},
)
// Another view or flow has its own tiles, whatever their keys.
watch(slot, () => (sharp.value = new Set()), { flush: 'sync' })
