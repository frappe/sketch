// Where everything that scrolls on a page is, and a way to put another drawing of that page at the same places: the enlarged
// page of the canvas is first a copy of the prototype's page and then the page itself (runtime/map/Live.vue). The two have no
// element in common, so what scrolls is known by where it is.
import { CAPS, type Place } from './protocol'

// How far off it may be: a scrollbar takes room on the one and not on the other.
const NEAR = 48

// Each after the ones it is in. `whole`: the page itself, which is as large as the window.
type Scroller = { el: Element; whole: boolean }
const extent = (e: Element) => [e.scrollHeight - e.clientHeight, e.scrollWidth - e.clientWidth]
function scrollersIn(page: Element, kinds: RegExp): Scroller[] {
	const styleOf = (e: Element) => e.ownerDocument.defaultView!.getComputedStyle(e)
	const inner = [...page.querySelectorAll('*')].filter((e) => {
		if (e.localName === 'body' || extent(e).every((n) => n < 1)) return false
		const css = styleOf(e)
		return kinds.test(css.overflowY) || kinds.test(css.overflowX) || e.scrollTop !== 0 || e.scrollLeft !== 0
	})
	return [...(extent(page).some((n) => n >= 1) ? [{ el: page, whole: true }] : []), ...inner.map((el) => ({ el, whole: false }))]
}
function boxOf({ el, whole }: Scroller) {
	const view = el.ownerDocument.defaultView!
	if (whole) return { x: 0, y: 0, w: view.innerWidth, h: view.innerHeight }
	const r = el.getBoundingClientRect()
	return { x: r.left, y: r.top, w: r.width, h: r.height }
}

// Read again and again while a person scrolls, so what scrolls is looked for once.
export function placesOf(page: Element): () => Place[] {
	const all = scrollersIn(page, /auto|scroll/).slice(0, CAPS.places)
	return () => all.map((s) => ({ ...boxOf(s), top: s.el.scrollTop, left: s.el.scrollLeft }))
}

// False as long as one of them cannot be where it was: the page is still too short, or that part is not there yet.
export function putAt(page: Element, places: Place[]): boolean {
	const there = scrollersIn(page, /auto|scroll|hidden/)
	const used = new Set<Scroller>()
	let all = true
	for (const { top, left, ...at } of places) {
		// Looked for one after another: where one is depends on how far the one round it is scrolled.
		const found = there
			.filter((s) => !used.has(s))
			.map((s) => ({ s, box: boxOf(s) }))
			.map(({ s, box }) => ({ s, off: Math.abs(box.x - at.x) + Math.abs(box.y - at.y) + Math.abs(box.w - at.w), high: Math.abs(box.h - at.h) }))
			.filter(({ off }) => off <= NEAR)
			.sort((a, b) => a.off + a.high - b.off - b.high)[0]?.s
		if (!found) {
			all &&= !top && !left
			continue
		}
		used.add(found)
		if (Math.abs(found.el.scrollTop - top) > 1 || Math.abs(found.el.scrollLeft - left) > 1) found.el.scrollTo({ top, left, behavior: 'instant' })
		all &&= Math.abs(found.el.scrollTop - top) <= 1 && Math.abs(found.el.scrollLeft - left) <= 1
	}
	return all
}
