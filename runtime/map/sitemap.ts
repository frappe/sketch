// The map of the screens: the first screen on top, then one column per area with each screen once, under the screen that
// leads to it. Areas with nothing under their screens come first, in short rows above the others or beside them. The rows share one grid of
// columns, and it wraps, and a long area goes on beside itself, whenever that makes the tiles bigger in the room there is.
import type { Screen } from '../record/types'
import { MARGIN, U_MAP, nameScale, noLayout, pageH, union, type Group, type Layout, type Placed } from './layout'

export type Box = { w: number; h: number }
type Area = { name: string; ids: string[] }

const TILE_W = 168
const TILE_H = pageH(TILE_W)
const INDENT = 36
// Where a tree line leaves a tile, from its left edge, and the radius of its corners.
const TRUNK = 16
const R = 6
const COL_GAP = 56
// From a column's left edge to its tiles: the line down the column stands there.
const GUTTER = 14
const SHORT_ROW_GAP = 30
const ROW_GAP = 56

// From the top of an area to its first row: the heading, which grows as the canvas zooms out, and 12px (at 100%) under it.
const headT = (screens: number) => (screens <= 14 ? 40 : screens <= 50 ? 54 : screens <= 100 ? 78 : 94) + 12 / U_MAP
// The name under a tile at a given scale of the names: 6 of margin, which does not scale, and a 13px line.
const labelH = (scale: number) => 6 + 13 * 1.4 * scale
const fitK = (box: Box, w: number, h: number) => Math.min(U_MAP, box.w / (w + MARGIN * 2), box.h / (h + MARGIN * 2))

type Column = {
	title: string
	roots: string[]
	children: Map<string, string[]>
	linked: boolean
	w: number
	rows: number
}

// The screens of one area as a tree, by the parent the recording gives each. A loop of parents has no top: its first screen
// is made one, so no screen is ever lost.
function columnOf(title: string, screens: Screen[], linked: boolean): Column {
	const ids = new Set(screens.map((s) => s.id))
	const children = new Map<string, string[]>()
	const roots: string[] = []
	const seen = new Set<string>()
	let rows = 0
	let deepest = 0
	const grow = (id: string, depth: number) => {
		seen.add(id)
		rows++
		deepest = Math.max(deepest, depth)
		for (const s of screens) {
			if (s.parent !== id || seen.has(s.id)) continue
			children.set(id, [...(children.get(id) ?? []), s.id])
			grow(s.id, depth + 1)
		}
	}
	const root = (id: string) => {
		roots.push(id)
		grow(id, 0)
	}
	for (const s of screens) if (!ids.has(s.parent)) root(s.id)
	for (const s of screens) if (!seen.has(s.id)) root(s.id)
	return { title, roots, children, linked, rows, w: deepest * INDENT + TILE_W }
}

function columnsOf(screens: Map<string, Screen>, areas: Area[], entry: Screen): Column[] {
	const cols: Column[] = []
	for (const a of areas) {
		const own = a.ids.map((id) => screens.get(id)!).filter((s) => s !== entry && s.linked)
		// The entry's own area goes without its title when both have the same name: the entry stands right above it.
		if (own.length) cols.push(columnOf(a.ids.includes(entry.id) && entry.name === a.name ? '' : a.name, own, true))
	}
	const loose = [...screens.values()].filter((s) => s !== entry && !s.linked)
	if (loose.length) cols.push(columnOf('Not linked', loose, false))
	return cols
}

// An area of up to three screens with nothing under them goes in a short row, a column for each screen.
const isShort = (c: Column) => c.linked && c.roots.length <= 3 && !c.children.size
// The areas and their screens in the order the canvas has them, for the panel and the enlarged pages: the first screen, the
// short rows, the taller areas, what is not linked; and in an area each screen before the ones under it.
export function readingOrder(screens: Map<string, Screen>, areas: Area[], home: string): Area[] {
	const sorted = areas.map((a) => {
		const own = a.ids.map((id) => screens.get(id)!)
		const c = columnOf(a.name, own, own.every((s) => s.linked))
		const under = (id: string): string[] => [id, ...(c.children.get(id) ?? []).flatMap(under)]
		return { rank: a.ids.includes(home) ? 0 : !c.linked ? 3 : isShort(c) ? 1 : 2, area: { name: a.name, ids: c.roots.flatMap(under) } }
	})
	return sorted.sort((a, b) => a.rank - b.rank).map((s) => s.area)
}

const sizeOf = (c: Column, id: string): number => 1 + (c.children.get(id) ?? []).reduce((n, kid) => n + sizeOf(c, kid), 0)
// A long area can go on in columns beside its first one, at most `most` tiles deep: the screens under its one root are dealt
// out from left to right, or its roots when it has several.
function deal(c: Column, most: number): string[][] {
	const one = c.roots.length === 1
	const start = one ? 1 : 0
	const parts: string[][] = [[]]
	let n = start
	for (const id of one ? (c.children.get(c.roots[0]) ?? []) : c.roots) {
		const add = sizeOf(c, id)
		if (n > start && n + add > most) {
			parts.push([])
			n = start
		}
		parts[parts.length - 1].push(id)
		n += add
	}
	return parts
}

type Row = { short: boolean; items: { c: Column; at: number }[] }
type Plan = ReturnType<typeof planner>
// The packings of the same columns: `n` columns across, an area broken after `most` tiles, names `label` high.
function planner(cols: Column[]) {
	const shorts = cols.filter(isShort)
	const talls = cols.filter((c) => !isShort(c))
	const dealt = new Map<number, Map<Column, string[][]>>()
	const partsAt = (most: number) => {
		let parts = dealt.get(most)
		if (!parts) dealt.set(most, (parts = new Map(talls.map((c) => [c, deal(c, most)]))))
		return parts
	}

	// `mixed`: the short areas stand in the same rows as the tall ones, not in rows of their own above them.
	function plan(label: number, n: number, most: number, head: number, mixed: boolean) {
		const pitch = TILE_H + label + 20
		const parts = partsAt(most)
		const span = (c: Column) => parts.get(c)?.length ?? c.roots.length
		const deep = (c: Column) => Math.max(...(parts.get(c) ?? [[]]).map((ids) => ids.reduce((sum, id) => sum + sizeOf(c, id), c.roots.length === 1 ? 1 : 0)))
		const height = (c: Column) => head + (isShort(c) ? 1 : deep(c)) * pitch - 20
		const rows: Row[] = []
		for (const list of mixed ? [cols.filter(isShort).concat(talls)] : [shorts, talls]) {
			let at = n
			for (const c of list) {
				if (at + span(c) > n) {
					rows.push({ short: true, items: [] })
					at = 0
				}
				rows[rows.length - 1].items.push({ c, at })
				if (!isShort(c)) rows[rows.length - 1].short = false
				at += span(c)
			}
		}
		const colW: number[] = []
		for (const r of rows) for (const { c, at } of r.items) for (let i = at; i < at + span(c); i++) colW[i] = Math.max(colW[i] ?? 0, c.w)
		const xs: number[] = []
		let x = 0
		for (const w of colW) {
			xs.push(x)
			x += w + COL_GAP
		}
		// The line above each row, and where the row starts.
		const lineY: number[] = []
		const topY: number[] = []
		let y = TILE_H + label + 24
		let bottom = y
		for (const r of rows) {
			lineY.push(y)
			topY.push(y + 24)
			bottom = y + 24 + Math.max(...r.items.map((q) => height(q.c)))
			y = bottom + (r.short ? SHORT_ROW_GAP : ROW_GAP)
		}
		const widthOf = (c: Column, at: number) => xs[at + span(c) - 1] - xs[at] + colW[at + span(c) - 1]
		// The least room a heading has: up to the first tile of the next area.
		const room = Math.min(...rows.flatMap((r) => r.items.map((q) => widthOf(q.c, q.at)))) + COL_GAP / 2
		return { pitch, height, parts, widthOf, room, rows, colW, xs, lineY, topY, w: x - COL_GAP + GUTTER, h: bottom }
	}

	const across = shorts.reduce((sum, c) => sum + c.roots.length, 0)
	const longest = Math.max(1, ...talls.map((c) => c.rows))
	const depths = [Infinity, ...[16, 13, 11, 9, 8, 7, 6, 5, 4].filter((n) => n < longest)]
	const range = (most: number): [number, number] => {
		const spans = [...partsAt(most).values()].map((p) => p.length)
		const least = Math.max(1, ...shorts.map((c) => c.roots.length), ...spans)
		return [least, Math.max(least, across + spans.reduce((a, b) => a + b, 0))]
	}
	return { plan, depths, range, ways: shorts.length && talls.length ? [false, true] : [false] }
}

// The packing with the biggest tiles in the room there is. The names under the tiles take room that depends on the zoom the
// map ends up at, so it is worked out again with the names at that zoom until the two agree.
function bestPlan({ plan, depths, range, ways }: Plan, screens: number, box: Box) {
	// A heading is 26px on screen up to the line above it on a map that fits small, so the line never runs through the words.
	const headAt = (k: number) => Math.max(headT(screens), 26 / k - 24)
	let k = 0.5
	let best = { n: 1, most: Infinity, mixed: false }
	for (let i = 0; i < 6; i++) {
		const label = labelH(nameScale(k))
		let score = -1
		let next = k
		for (const most of depths) {
			const [least, last] = range(most)
			for (let n = last; n >= least; n--) for (const mixed of ways) {
				const p = plan(label, n, most, headAt(k), mixed)
				const fit = fitK(box, p.w, p.h)
				// Rows cost a little: with tiles as big, the plainer map wins. An area reads best in one column, so it is only
				// broken up when that makes the tiles much bigger. A map that keeps all its headings (they need 40px on
				// screen, MapCanvas.vue) wins over a slightly bigger one that loses some.
				const now = fit * (p.room * fit < 40.5 ? 0.85 : 1) * (1 - 0.004 * (p.rows.length - 1)) * (most === Infinity ? 1 : 0.75)
				if (now <= score + 1e-9) continue
				score = now
				best = { n, most, mixed }
				next = fit
			}
		}
		const done = Math.abs(next - k) / k < 0.01
		k = next
		if (done) break
	}
	return { ...plan(labelH(nameScale(k)), best.n, best.most, headAt(k), best.mixed), ...best, k, head: headAt(k), label: labelH(nameScale(k)) }
}

type End = { id: string; x: number; y: number }
// The lines from one screen to the ones under it: down from its bottom edge at `x`, and a short branch into each. The
// columns beside the first one have a line down each, off one that runs across above their first tile.
type Trunk = { id: string; x: number; y: number; ends: End[]; beside: { x: number; y: number; ends: End[] }[] }
// The line down the left of a column, from the line above its row into each of its roots.
type Drop = { row: number; x: number; ends: End[] }
const corner = (x: number, e: End) => `V${e.y - R}Q${x} ${e.y} ${x + R} ${e.y}H${e.x}`
function branches(x: number, y: number, ends: End[]) {
	const last = ends[ends.length - 1]
	return `M${x} ${y}${corner(x, last)}${ends.slice(0, -1).map((e) => `M${x} ${e.y}H${e.x}`).join('')}`
}

export function layoutSitemap(screens: Map<string, Screen>, areas: Area[], home: string, box: Box): Layout {
	const entry = screens.get(home) ?? [...screens.values()][0]
	if (!entry) return noLayout('map-empty')
	const tiles = new Map<string, Placed>()
	const cols = columnsOf(screens, areas, entry)
	const placeAt = (label: number) => (id: string, x: number, y: number) => {
		const body = { x, y, w: TILE_W, h: TILE_H }
		tiles.set(id, { body, cell: { ...body, h: TILE_H + label } })
	}
	const base = { kind: 'map' as const, tiles, cellW: TILE_W, head: headT(screens.size) }
	// Nothing to branch into: one tile and no tree.
	if (!cols.length) {
		placeAt(labelH(1))(entry.id, 0, 0)
		return { ...base, key: 'map-1', bounds: union([tiles.get(entry.id)!.cell], MARGIN), groups: [], tree: '' }
	}

	const P = bestPlan(planner(cols), screens.size, box)
	const { rows, xs, colW, lineY, topY, pitch } = P
	const put = placeAt(P.label)
	const groups: Group[] = []
	const trunks: Trunk[] = []
	const drops: Drop[] = []
	// 2.5px on screen between a line and the name beside it, at the size the map is fitted to.
	const clear = 2.5 / P.k
	const endOf = (id: string): End => {
		const b = tiles.get(id)!.body
		return { id, x: b.x, y: b.y + TILE_H / 2 }
	}

	rows.forEach((row, r) => {
		for (const { c, at } of row.items) {
			const left = xs[at] + GUTTER
			const top = topY[r] + P.head
			const w = P.widthOf(c, at)
			const parts = P.parts.get(c)
			const ids: string[] = []
			const add = (id: string, x: number, y: number) => {
				ids.push(id)
				put(id, x, y)
			}
			groups.push({ area: c.title, rect: { x: left, y: topY[r], w, h: P.height(c) }, w: w + COL_GAP / 2, ids })
			if (!parts) {
				c.roots.forEach((id, i) => {
					add(id, xs[at + i] + GUTTER, top)
					drops.push({ row: r, x: xs[at + i], ends: [endOf(id)] })
				})
				continue
			}
			const one = c.roots.length === 1
			const stack = (id: string, depth: number, x: number, n: number): number => {
				add(id, x + depth * INDENT, top + n * pitch)
				return (c.children.get(id) ?? []).reduce((next, kid) => stack(kid, depth + 1, x, next), n + 1)
			}
			if (one) add(c.roots[0], left, top)
			parts.forEach((list, i) => list.reduce((n, id) => stack(id, one ? 1 : 0, xs[at + i] + GUTTER, n), one ? 1 : 0))
			for (const [id, kids] of c.children) {
				const tile = tiles.get(id)!
				const split = one && id === c.roots[0] && parts.length > 1
				tile.trunk = TRUNK + clear
				trunks.push({
					id,
					x: tile.body.x + TRUNK,
					y: tile.body.y + TILE_H,
					ends: (split ? parts[0] : kids).map(endOf),
					beside: split ? parts.slice(1).map((list, i) => ({ x: xs[at + i + 1] + GUTTER + TRUNK, y: top + pitch - 10, ends: list.map(endOf) })) : [],
				})
			}
			if (c.linked) (one ? [c.roots] : parts).forEach((list, i) => drops.push({ row: r, x: xs[at + i], ends: list.map(endOf) }))
		}
	})

	const homeX = Math.max(0, (P.w - TILE_W) / 2)
	put(entry.id, homeX, 0)
	const homeLine = homeX + TRUNK
	if (drops.length) tiles.get(entry.id)!.trunk = TRUNK + clear
	// The entry's line goes down to the next row through the clear gutter nearest to it, never through an area that takes
	// several columns. A short row's tiles are not indented, so its gutters are wider.
	const passes = rows.map((row) => {
		let x = xs[0] - 24
		let least = Infinity
		for (let i = 0; i < colW.length - 1; i++) {
			const gutter = (xs[i] + GUTTER + (row.short ? TILE_W : colW[i]) + xs[i + 1]) / 2
			if (row.items.some((q) => !row.short && q.at <= i && i + 1 < q.at + (P.parts.get(q.c)?.length ?? q.c.roots.length))) continue
			if (Math.abs(gutter - homeX - TILE_W / 2) >= least) continue
			least = Math.abs(gutter - homeX - TILE_W / 2)
			x = gutter
		}
		return x
	})

	let tree = ''
	for (const t of trunks) {
		tree += branches(t.x, t.y, t.ends)
		if (t.beside.length) tree += `M${t.x} ${t.beside[0].y}H${t.beside[t.beside.length - 1].x}`
		for (const b of t.beside) tree += branches(b.x, b.y, b.ends)
	}
	if (drops.length) tree += `M${homeLine} ${TILE_H}V${lineY[0]}`
	// Across above a row: from where the line comes down, to each column of it and to where the line goes on to the next.
	let from = homeLine
	const lined = rows.map((_, r) => r).filter((r) => drops.some((d) => d.row === r))
	lined.forEach((r, i) => {
		const here = drops.filter((d) => d.row === r)
		const next = lined[i + 1]
		const xs = [from, ...here.map((d) => d.x), ...(next === undefined ? [] : [passes[r]])]
		tree += `M${Math.min(...xs)} ${lineY[r]}H${Math.max(...xs)}`
		for (const d of here) tree += branches(d.x, lineY[r], d.ends)
		from = passes[r]
		if (next !== undefined) tree += `M${from} ${lineY[r]}V${lineY[next]}`
	})

	// The same lines, only between two tiles of the set: a screen and the ones under it, and the entry and its areas.
	const litTree = (ids: Set<string>) => {
		let d = ''
		for (const t of trunks) {
			if (!ids.has(t.id)) continue
			for (const e of t.ends) if (ids.has(e.id)) d += `M${t.x} ${t.y}${corner(t.x, e)}`
			for (const b of t.beside) for (const e of b.ends) if (ids.has(e.id)) d += `M${t.x} ${t.y}V${b.y}H${b.x}${corner(b.x, e)}`
		}
		if (!ids.has(entry.id)) return d
		for (const drop of drops) {
			for (const e of drop.ends) {
				if (!ids.has(e.id)) continue
				d += `M${homeLine} ${TILE_H}V${lineY[0]}`
				for (let r = 0; r < drop.row; r++) d += `H${passes[r]}V${lineY[r + 1]}`
				d += `H${drop.x}${corner(drop.x, e)}`
			}
		}
		return d
	}
	return {
		...base,
		head: P.head,
		key: `map-${screens.size}-${rows.length}x${P.n}x${P.most}${P.mixed ? 'm' : ''}-${Math.round(P.label)}`,
		bounds: union([...[...tiles.values()].map((t) => t.cell), ...groups.map((g) => g.rect)], MARGIN),
		groups,
		tree,
		litTree,
	}
}
