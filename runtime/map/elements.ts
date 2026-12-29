// What is on the pictures: the elements of each, as the recorder saw them (checkd/record-lib.mjs `__elements`). A comment or
// a note is on the element that was clicked, and its pin stays on it when the page is laid out anew.
import { shallowRef } from 'vue'
import type { TileTarget } from '../shared/tiles'
import type { Anchor } from '../shell/comments'
import { PAGE, type Rect } from './layout'
import { bodyAt } from './camera'
import { optionAt, PART_EDGE, shownOf } from './model'
import { recording } from './recording'
import { tileInfo } from './store'
import { boot } from './boot'

export type El = Rect & Omit<TileTarget, 'x' | 'y'>
type Row = [string, number, number, number, number, string, string, string]

// Those of a whole recording are one file, by the number of the picture. It is fetched when the first is asked for.
type Lists = Record<string, Row[]>
let asked = { stamp: '', all: Promise.resolve<Lists>({}) }
const held = shallowRef({ stamp: '', all: {} as Lists })
function load(): Promise<Lists> {
	const stamp = recording.value?.stamp ?? ''
	if (asked.stamp !== stamp) {
		const all: Promise<Lists> = fetch(`${boot.base}${stamp}/elements.gz`, { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : {})).catch(() => ({}))
		asked = { stamp, all }
		void all.then((all) => asked.stamp === stamp && (held.value = { stamp, all }))
	}
	return asked.all
}
const selectorOf = (place: string) => place.split('.').map((n) => `:nth-child(${+n + 1})`).join(' > ')
const read = new WeakMap<Row[], El[]>()
function listOf(all: Lists, pic: string): El[] {
	const rows = all[recording.value?.map.pics[pic]?.[0] ?? '']
	if (!rows) return []
	if (!read.has(rows)) read.set(rows, rows.map(([place, x, y, w, h, tag, text, label]) => ({ selector: selectorOf(place), x, y, w, h, tag, text, label })))
	return read.get(rows)!
}
export function elementsOf(pic: string): El[] {
	if (held.value.stamp === recording.value?.stamp) return listOf(held.value.all, pic)
	void load()
	return []
}

// ---- A tile and its page
// What of the page a tile shows, and where on the tile: a part keeps its proportions in a tile that is higher (Pic.vue).
// `before`: what it showed when every option of a set had a tile as large as the largest one needs.
type Sheet = { pic: string; page: Rect; on: Rect; own: Rect | null; before: Rect | null }
function sheetOf(key: string): Sheet | null {
	const pic = tileInfo(key)?.pic
	const b = bodyAt(key, 1)
	if (!pic || !b) return null
	const at = optionAt(key)
	const part = at?.set.isPart ? at.option.part : null
	const page = at?.set.isPart ? shownOf(at.set, at.option) : { x: 0, y: 0, ...PAGE }
	const k = Math.min(b.w / page.w, b.h / page.h)
	const [w, h] = at?.set.isPart ? [(page.w * k) / b.w, (page.h * k) / b.h] : [1, 1]
	return {
		pic,
		page,
		on: { x: (1 - w) / 2, y: (1 - h) / 2, w, h },
		own: part ? { x: part[0] - 2, y: part[1] - 2, w: part[2] + 4, h: part[3] + 4 } : null,
		before: part && { ...at!.set.frame, x: part[0] - PART_EDGE, y: part[1] - PART_EDGE },
	}
}
const toPage = ({ page, on }: Pick<Sheet, 'page' | 'on'>, fx: number, fy: number) => ({ x: page.x + ((fx - on.x) / on.w) * page.w, y: page.y + ((fy - on.y) / on.h) * page.h })
const toTile = ({ page, on }: Sheet, x: number, y: number) => ({ fx: on.x + ((x - page.x) / page.w) * on.w, fy: on.y + ((y - page.y) / page.h) * on.h })
const inside = (r: Rect, x: number, y: number) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h
const within = (r: Rect, of: Rect) => inside(of, r.x, r.y) && inside(of, r.x + r.w, r.y + r.h)
const drawnOn = (s: Sheet, all: El[]) => (s.own ? all.filter((e) => within(e, s.own!)) : all)

// The list of a tile's picture is there: a box opened from a list or a link then stands at its pin.
export const ready = async (key: string) => listOf(await load(), sheetOf(key)?.pic ?? '')

// The smallest one under a place on a tile, and the last of two as small: that is the one in front, or the one inside.
function under(s: Sheet, all: El[], fx: number, fy: number): El | null {
	const { x, y } = toPage(s, fx, fy)
	let best: El | null = null
	for (const e of drawnOn(s, all)) if (inside(e, x, y) && (!best || e.w * e.h <= best.w * best.h)) best = e
	return best
}
export type Aim = { key: string; el: El; box: { left: number; top: number; width: number; height: number } }
export function aimAt(key: string, fx: number, fy: number): Aim | null {
	const s = sheetOf(key)
	const el = s && under(s, elementsOf(s.pic), fx, fy)
	if (!el) return null
	const [from, to] = [toTile(s, el.x, el.y), toTile(s, el.x + el.w, el.y + el.h)]
	const [left, top] = [Math.max(0, from.fx), Math.max(0, from.fy)]
	return { key, el, box: { left, top, width: Math.min(1, to.fx) - left, height: Math.min(1, to.fy) - top } }
}
// What a click is on, as a comment or a note stores it. It waits for the list: with no pointer over the tile before it, a finger is there first.
export async function targetAt(key: string, fx: number, fy: number): Promise<TileTarget | null> {
	const s = sheetOf(key)
	const el = s && under(s, listOf(await load(), s.pic), fx, fy)
	if (!el) return null
	const { x, y } = toPage(s, fx, fy)
	const { selector, tag, text, label } = el
	return { selector, x: (x - el.x) / el.w, y: (y - el.y) / el.h, tag, text, label }
}

// ---- Where a pin is now
// Its element, by its place while it is the same one, else the one that has its words, nearest to where it was. One without
// words has nothing to be found by, and its pin is where it was on the tile.
type Kept = Pick<Anchor, 'offset' | 'target'>
export function placeOf(key: string, { offset, target }: Kept): { fx: number; fy: number } {
	const was = { fx: offset.x, fy: offset.y }
	const s = target && sheetOf(key)
	if (!s) return was
	const all = drawnOn(s, elementsOf(s.pic))
	const alike = all.filter((e) => e.tag === (target.tag ?? '') && e.text === (target.text ?? '') && e.label === (target.label ?? ''))
	// Where it was on the page: an older pin was put on a larger tile, so the nearer of the two counts.
	const olds = [toPage(s, was.fx, was.fy), ...(s.before ? [toPage({ page: s.before, on: { x: 0, y: 0, w: 1, h: 1 } }, was.fx, was.fy)] : [])]
	const far = (e: El) => Math.min(...olds.map((old) => Math.hypot(e.x + target.x * e.w - old.x, e.y + target.y * e.h - old.y)))
	const el = alike.find((e) => e.selector === target.selector) ?? (target.text || target.label ? alike.sort((a, b) => far(a) - far(b))[0] : undefined)
	return el ? toTile(s, el.x + target.x * el.w, el.y + target.y * el.h) : was
}
