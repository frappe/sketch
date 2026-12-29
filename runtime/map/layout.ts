// What both canvases share: the shape of a layout, and the sizes of the words on it.
//
// A layout has units of its own (a tile is 168 wide on the map and 272 in a flow). The world is drawn U times bigger than
// that, so a tile is 400px wide on the map, and 544px in a flow, at the 100% the zoom button shows.
import type { Decision } from './shape'

export type Rect = { x: number; y: number; w: number; h: number }
// `cell`: the tile with its name, which needs more room than a small option has (`nameRoom`). `trunk`: how far in from each
// side the name stays clear of a tree line that leaves from the bottom edge of the tile.
export type Placed = { body: Rect; cell: Rect; trunk?: number }
// `w`: the room its heading has.
export type Group = { area: string; rect: Rect; w: number; ids: string[] }
export type Layout = {
	kind: 'map' | 'flow' | 'wrap' | 'empty'
	key: string
	tiles: Map<string, Placed>
	bounds: Rect
	groups: Group[]
	// The map: the width of a tile's cell, from the top of a section to its first row, the lines of the tree, and the part
	// of it between the tiles of a set.
	cellW: number
	head: number
	tree: string
	litTree?: (ids: Set<string>) => string
	flow?: FlowGeo
	wrap?: WrapGeo
}
// Variants and States (grid.ts). `openK`: the scale it opens at, and the one its words are measured by. `minK`: the furthest
// out, where seeing all of it at once would leave nothing to see. `w`: how wide a tile of a page is.
export type WrapGeo = {
	openK: number
	minK?: number
	w: number
	// All the sets or screens, or one on its own with the names over its tiles.
	overview: boolean
	heads: Head[]
	// What belongs together: the tiles of a set, of a screen, or of an option's own states.
	rows: Row[]
	// Where the title of the one that is open stands: its bottom left corner.
	title?: { x: number; y: number; w: number }
	// The place after the last tile, to ask for one more state.
	slot?: Rect
}
// `y`: the top of the first tiles under it. `own`: what stands right under it has the same name.
export type Head = { id: string; x: number; y: number; w: number; own?: boolean }
export type Row = { id: string; x: number; y: number; w: number; bottom: number }
export type FlowGeo = {
	gap: number
	tw: number
	th: number
	rowCount: number
	// The row each tile is on. Rows are spread by the words between them (flow.ts `flowRoom`), so a tile's own y is 0.
	row: Map<string, number>
	notes: boolean
	// The scale from which all the words have room, and the one from which the names do.
	full: number
	names: number
	// The left edge of the first tile, the right edge of the last thing, and the last name of each row.
	x: number
	right: number
	ends: { x: number; text: string }[]
	title: { name: string; goal: string }
	decisions: (Decision & { x: number; boxW: number })[]
}

// A tile is exactly the page it shows, so its height and its corners follow its width.
export const PAGE = { w: 1280, h: 800 }
export const pageH = (w: number) => (w * PAGE.h) / PAGE.w
export const tileRadius = (w: number) => (6 * w) / PAGE.w

export const U_MAP = 400 / 168
export const U_FLOW = 2
// A page on Variants and States is as wide as in a flow.
export const TILE_W = 272
// The room round a map that the fit leaves.
export const MARGIN = 32

export const noLayout = (key: string): Layout => ({ kind: 'empty', key, tiles: new Map(), bounds: { x: 0, y: 0, w: 0, h: 0 }, groups: [], cellW: 0, head: 0, tree: '' })

export function union(rects: Rect[], margin: number): Rect {
	const x = Math.min(...rects.map((r) => r.x)) - margin
	const y = Math.min(...rects.map((r) => r.y)) - margin
	return { x, y, w: Math.max(...rects.map((r) => r.x + r.w)) + margin - x, h: Math.max(...rects.map((r) => r.y + r.h)) + margin - y }
}

// On screen a name under a tile is 11px near the fit, grows with the zoom to its 13px at 100%, and holds there. This is its
// scale on a canvas drawn at scale k.
export const nameScale = (k: number) => Math.max(11, 13 * Math.min(1, k / U_MAP)) / (13 * k)
// How wide the name of a tile of Variants or States is on screen, on a canvas drawn at scale k. Over the tile, the three dots
// take the last DOTS of it (TileDots.vue).
export const DOTS = 28
export const NAME = { over: 160 + DOTS, under: 120 }
export const nameRoom = ({ body, cell }: Placed, k: number, over = false) => Math.max(body.w * k, Math.min(over ? NAME.over : NAME.under, cell.w * k))
// Whether a tile this wide has room for its name.
export const namesFit = (cellW: number, k: number) => cellW * k >= 60
// The headings: 14px at 100% and above, shrinking with the canvas below it, but not under 11px.
export const headScale = (k: number) => Math.max(11 / 14 / k, Math.min(1 / k, 1 / U_MAP))
// Addresses (12px under the name) are drawn from this zoom.
export const PATHS_FROM = 0.5

// The words of a flow: each size is the one on screen at 100% and above. Below that it shrinks with the canvas, but not
// under its floor. The title of the flow and what it is for keep one size.
export const TYPE = {
	title: { base: 16, floor: 16 },
	goal: { base: 13, floor: 13 },
	body: { base: 13, floor: 11 },
	small: { base: 12, floor: 11 },
}
// The size of a text in canvas units, at canvas scale k.
export const worldFont = (t: { base: number; floor: number }, k: number) => Math.max(t.floor, t.base * Math.min(1, k / U_FLOW)) / k
