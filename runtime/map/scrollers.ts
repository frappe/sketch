// What scrolls on a copy of a page (copies.ts), for the enlarged page: found and measured on the copy itself.
import { PAGE, type Rect } from './layout'

// `at`: where it is on the page. `more`: how far it scrolls.
export type Scroller = { el: Element; at: Rect; more: number }

const MOST = 12
const [LEAST_W, LEAST_H, LEAST_MORE] = [160, 120, 24]
const boxOf = (doc: Document) => doc.getElementById('copy')!
const seen = (e: Element): Rect => {
	const r = e.getBoundingClientRect()
	const [x, y] = [Math.max(0, r.left + e.clientLeft), Math.max(0, r.top + e.clientTop)]
	return { x, y, w: Math.min(PAGE.w, r.left + e.clientLeft + e.clientWidth) - x, h: Math.min(PAGE.h, r.top + e.clientTop + e.clientHeight) - y }
}
// One mostly covered, by a dialog and its shade, does not scroll for the person either.
function isFree(doc: Document, el: Element, { x, y, w, h }: Rect) {
	const across = [0.1, 0.3, 0.5, 0.7, 0.9]
	const hits = across.flatMap((a) => across.map((b) => doc.elementFromPoint(x + w * a, y + h * b)))
	return hits.filter((o) => o && (el.contains(o) || o.contains(el))).length >= hits.length * 0.6
}

// The largest first, and never one in another.
export function scrollersOf(doc: Document): Scroller[] {
	const box = boxOf(doc)
	const styleOf = (e: Element) => doc.defaultView!.getComputedStyle(e)
	const found: Scroller[] = []
	const all = [box, ...box.querySelectorAll('*')]
		.filter((e) => e.scrollHeight - e.clientHeight > LEAST_MORE && e.localName !== 'textarea' && (e === box || /auto|scroll/.test(styleOf(e).overflowY)))
		.map((el) => ({ el, at: seen(el), more: el.scrollHeight - el.clientHeight }))
		.sort((a, b) => b.at.w * b.at.h - a.at.w * a.at.h)
	for (const s of all) {
		if (found.length === MOST || s.at.w < LEAST_W || s.at.h < LEAST_H) continue
		if (found.some((o) => o.el.contains(s.el) || s.el.contains(o.el))) continue
		if (isFree(doc, s.el, s.at)) found.push(s)
	}
	return found
}
