// Where the tiles of Variants and States go. A whole page is TILE_W wide in the canvas's units, everywhere; what differs is the
// scale a view opens at (`openK`). The room for words is given in pixels on screen at that scale, and shrinks and grows with
// the canvas from there.
import { NAME, TILE_W, noLayout, pageH, type Head, type Layout, type Placed, type Rect, type Row } from './layout'
import { isFitted, shownOf, type MapSet, type StateLine, type StateScreen } from './model'

export type Box = { w: number; h: number }
const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n))
const wrapLayout = (key: string, tiles: Map<string, Placed>, bounds: Rect, wrap: Layout['wrap']): Layout => ({ ...noLayout(key), kind: 'wrap', tiles, bounds, cellW: TILE_W, wrap })
const at = (x: number, y: number, w: number, h: number, cell = w): Placed => ({ body: { x, y, w, h }, cell: { x, y, w: cell, h } })
// The name of a section stands over its first tiles, under a hairline (SectionHead.vue). Zoomed out it holds 11px, so an
// overview keeps this much clear over its first one.
const OVER = 20
// The furthest out where an overview is one long column (the sets, and everything in a narrow window): a tile of 56px. All of
// it at once would be a sliver, with the names over the tiles.
const COLUMN_MIN = 56 / TILE_W
// From the tiles up to the name of what they are of, on screen.
export const FOOT = { set: 26, screen: 20, area: 52, own: 42 }

// ---- The tiles of a set, on screen at the scale it opens at. `cell`: the room one takes in its row, with its name.
export type Tile = { w: number; h: number; cell: number }
// `by`: how much larger or smaller than in the prototype, the same for all of them, so their sizes compare. `name`: the least
// room for a name over or under an option that is smaller than that.
export function tilesOf(set: MapSet, by: number, name: number): Tile[] {
	const least = isFitted(set) ? name : 0
	const tiles = set.options.map((o) => {
		const { w, h } = shownOf(set, o)
		return { w: w * by, h: h * by, cell: Math.max(w * by, least) }
	})
	// Options that are as wide as each other stand in columns, also when some have an edge of ours and others have none.
	const widths = set.options.flatMap((o) => (o.part ? [o.part[2]] : []))
	const cell = Math.max(...tiles.map((t) => t.cell))
	return Math.max(...widths) - Math.min(...widths) <= 1 ? tiles.map((t) => ({ ...t, cell })) : tiles
}
// Side by side from left to right with their tops in line, until the row is `wide` or has `cols` of them. A row is as tall as
// its tallest tile, and the next one is `drop` under that.
export function inRows(tiles: Tile[], gap: number, drop: number, wide: number, cols = Infinity) {
	const spots: { x: number; y: number }[] = []
	let [x, y, tall, count, right] = [0, 0, 0, 0, 0]
	for (const t of tiles) {
		if (count && (count === cols || x + t.cell > wide + 0.5)) {
			y += tall + drop
			x = tall = count = 0
		}
		spots.push({ x, y })
		x += t.cell + gap
		count++
		tall = Math.max(tall, t.h)
		right = Math.max(right, x - gap)
	}
	return { spots, w: right, h: y + tall }
}
export const placeAt = (spot: { x: number; y: number }, t: Tile, k: number) => at(spot.x / k, spot.y / k, t.w / k, t.h / k, t.cell / k)
// The largest size up to `most` that still fits.
export function largest(most: number, fits: (size: number) => boolean) {
	if (fits(most)) return most
	let [lo, hi] = [0, most]
	for (let i = 0; i < 30; i++) {
		const size = (lo + hi) / 2
		if (fits(size)) lo = size
		else hi = size
	}
	return lo
}

// ---- Every set of variants: each is a section of its own, under a hairline, and starts a new line.
const S = { head: 60, gap: 16, set: 72, row: 22, cap: 24 }
// A tile narrower than this has no room for its name.
const LEAST_W = 96
// A set that is a part of the page has tiles of that part's proportions, about as large in all as a tile of a page is, and
// never larger than the part is in the prototype.
function partSize({ frame }: MapSet, page: number): Box {
	const ratio = frame.w / frame.h
	const w = Math.min(page * Math.sqrt(ratio * pageH(1)), frame.w, page * 2.5)
	const h = w / ratio
	const most = page * 1.1
	const size = h > most ? { w: most * ratio, h: most } : { w, h }
	return { w: Math.max(LEAST_W, size.w), h: Math.max(32, size.h) }
}
export function layoutSets(sets: MapSet[], box: Box): Layout {
	if (!sets.length) return noLayout('variants')
	const size = (cols: number) => (box.w - (cols - 1) * S.gap) / cols
	let cols = 6
	while (cols > 1 && size(cols) < 132) cols--
	while (size(cols) > 220) cols++
	const page = size(cols)
	const k = page / TILE_W
	const u = (px: number) => px / k
	const tiles = new Map<string, Placed>()
	const rows: Row[] = []
	let y = 0
	let right = 0
	for (const set of sets) {
		const t = set.isPart ? partSize(set, page) : { w: page, h: pageH(page) }
		t.w = Math.min(t.w, box.w)
		// The size of the largest option is what all of them are drawn by.
		const all = isFitted(set) ? tilesOf(set, Math.min(1, t.w / set.frame.w, t.h / set.frame.h), NAME.under) : set.options.map(() => ({ ...t, cell: t.w }))
		const { spots, w, h } = inRows(all, S.gap, S.cap + S.row, box.w)
		y += S.head
		const top = y
		set.options.forEach((o, i) => tiles.set(o.pic, placeAt({ x: spots[i].x, y: y + spots[i].y }, all[i], k)))
		y += h + S.cap
		right = Math.max(right, w)
		rows.push({ id: set.id, x: 0, y: u(top), w: 0, bottom: u(y) })
		y += S.set
	}
	// The hairlines are as wide as the widest set, and wide enough for a name.
	const w = u(Math.max(right, Math.min(box.w, 360)))
	const heads: Head[] = rows.map((r) => ({ id: r.id, x: 0, y: r.y, w }))
	return wrapLayout(`variants ${sets.map((s) => s.id).join()}`, tiles, { x: 0, y: -u(OVER), w, h: u(y - S.set + OVER) }, {
		openK: k,
		minK: COLUMN_MIN,
		w: TILE_W,
		overview: true,
		heads,
		rows: rows.map((r) => ({ ...r, w })),
	})
}

// ---- One set's options, or one screen's states: the number of columns that shows every tile whole and as large as it can be.
// When a tile would be under 240 on screen but everything still fits, the columns that leave the fewest empty places win (15
// options are 5 by 3). When not even that fits, a tile is 240 and the view scrolls.
export const W = { title: 62, name: 28, gap: 24, group: 64, least: 240, whole: 190 }
// `groups`: the tiles by what they are of, the first under the title and each other one under a name of its own.
type Group = { id: string; keys: string[] }
function layoutOne(key: string, groups: Group[], ratio: number, most: number, box: Box, narrow: boolean, slot: boolean): Layout {
	const counts = groups.map((g, i) => g.keys.length + (slot && !i ? 1 : 0))
	const n = Math.max(...counts)
	const least = Math.min(W.least, most)
	const linesAt = (c: number) => counts.reduce((all, count) => all + Math.ceil(count / c), 0)
	const wordsAt = (c: number) => W.title + linesAt(c) * W.name + (linesAt(c) - groups.length) * W.gap + (groups.length - 1) * W.group
	const sizeAt = (c: number) => Math.min((box.w - (c - 1) * W.gap) / c, (box.h - wordsAt(c)) / linesAt(c) / ratio, most)
	let [best, cols] = [0, 1]
	for (let c = 1; c <= n; c++) if (sizeAt(c) > best + 0.5) [best, cols] = [sizeAt(c), c]
	if (best < least && best >= W.whole) {
		const spareAt = (c: number) => counts.reduce((all, count) => all + Math.ceil(count / c) * c - count, 0)
		for (let c = 1; c <= n; c++) if (sizeAt(c) >= W.whole && spareAt(c) < spareAt(cols)) cols = c
		best = sizeAt(cols)
	} else if (best < least) {
		cols = clamp(Math.floor((box.w + W.gap) / (least + W.gap)), 1, n)
		best = Math.min(least, box.w)
	}
	// In a narrow window one column fills the width.
	if (cols === 1 && narrow) best = Math.min(box.w, most)
	const k = best / TILE_W
	const u = (px: number) => px / k
	const h = TILE_W * ratio
	const pitch = h + u(W.name + W.gap)
	const tiles = new Map<string, Placed>()
	const rows: Row[] = []
	const w = cols * TILE_W + (cols - 1) * u(W.gap)
	let slotAt: Rect | undefined
	let y = 0
	groups.forEach((g, i) => {
		const place = (n: number) => at((n % cols) * (TILE_W + u(W.gap)), y + Math.floor(n / cols) * pitch, TILE_W, h)
		g.keys.forEach((id, n) => tiles.set(id, place(n)))
		if (slot && !i) slotAt = place(g.keys.length).body
		const bottom = y + Math.ceil(counts[i] / cols) * pitch - u(W.name + W.gap)
		rows.push({ id: g.id, x: 0, y, w, bottom })
		y = bottom + u(W.group + W.name)
	})
	return opened(`${key} ${groups.map((g) => g.keys.join()).join(' ')}`, tiles, rows, w, k, box, slotAt)
}
// One that is open on its own, under its title, at the scale `k` it opens at.
export function opened(key: string, tiles: Map<string, Placed>, rows: Row[], w: number, k: number, box: Box, slot?: Rect): Layout {
	const u = (px: number) => px / k
	const tall = Math.max(...rows.map((r) => r.bottom))
	// Room left over goes half above, so a few tiles stand in the middle of the canvas.
	const spare = Math.max(0, box.h / k - tall - u(W.title + W.name)) / 2
	return wrapLayout(key, tiles, { x: 0, y: -u(W.title + W.name) - spare, w, h: tall + u(W.title + W.name) + spare * 2 }, {
		openK: k,
		w: TILE_W,
		overview: false,
		heads: rows.slice(1).map((r) => ({ id: r.id, x: 0, y: r.y, w })),
		rows,
		title: { x: 0, y: -u(W.name + 14), w },
		slot,
	})
}
// The proportions of a set's tiles when it is open, and how large they get on screen.
export const pageOfSet = (set: MapSet) => ({ ratio: set.frame.h / set.frame.w, most: set.isPart ? clamp(set.frame.w * 1.25, 200, 800) : 800 })
// Options at their own sizes, by the same rules as above. `size` is how wide the largest one's tile is on screen.
const MUCH = 1.1
function layoutFitted(set: MapSet, box: Box, narrow: boolean): Layout {
	const { most } = pageOfSet(set)
	const least = Math.min(W.least, most)
	const count = set.options.length
	const tilesAt = (size: number) => tilesOf(set, size / set.frame.w, NAME.over)
	const rowsAt = (size: number, cols: number, wide = Infinity) => inRows(tilesAt(size), W.gap, W.name + W.gap, wide, cols)
	const sizeAt = (cols: number, wide?: number) =>
		largest(most, (size) => {
			const { w, h } = rowsAt(size, cols, wide)
			return w <= box.w + 0.5 && h + W.title + W.name <= box.h
		})
	// They are there to be seen side by side: fewer in a row only when that shows them a good deal larger, and no larger than
	// in the prototype. The last way is as many in each row as go in it, for options of very different widths.
	let [size, cols, wide] = [sizeAt(count), count, Infinity]
	const better = (other: number) => Math.min(other, set.frame.w) >= size * MUCH
	for (let c = count - 1; c >= 1; c--) if (better(sizeAt(c))) [size, cols] = [sizeAt(c), c]
	if (better(sizeAt(count, box.w))) [size, cols, wide] = [sizeAt(count, box.w), count, box.w]
	if (size < least && size >= W.whole) {
		const spareAt = (c: number) => Math.ceil(count / c) * c - count
		if (wide === Infinity) for (let c = 1; c <= count; c++) if (sizeAt(c) >= W.whole && spareAt(c) < spareAt(cols)) cols = c
		size = sizeAt(cols, wide)
	} else if (size < least) [size, cols, wide] = [Math.min(least, box.w), count, box.w]
	if (narrow && rowsAt(size, cols, wide).spots.every(({ x }) => !x)) [size, cols] = [Math.min(box.w, most), 1]
	const k = size / TILE_W
	const all = tilesAt(size)
	const { spots, w, h } = rowsAt(size, cols, wide)
	const tiles = new Map(set.options.map((o, i) => [o.pic, placeAt(spots[i], all[i], k)]))
	// The title has room over a column of small ones.
	const room = Math.max(w, Math.min(box.w, 360)) / k
	return opened(`set ${set.id} ${[...tiles.keys()].join()}`, tiles, [{ id: set.id, x: 0, y: 0, w: room, bottom: h / k }], room, k, box)
}
export function layoutSet(set: MapSet, box: Box, narrow: boolean): Layout {
	if (isFitted(set)) return layoutFitted(set, box, narrow)
	const { ratio, most } = pageOfSet(set)
	return layoutOne(`set ${set.id}`, [{ id: set.id, keys: set.options.map((o) => o.pic) }], ratio, most, box, narrow, false)
}
export const layoutScreen = (id: string, lines: StateLine[], box: Box, narrow: boolean, slot: boolean) =>
	layoutOne(
		`states ${id}`,
		lines.map((l) => ({ id: l.id, keys: l.tiles.map((t) => t.key) })),
		pageH(1),
		800,
		box,
		narrow,
		slot,
	)

// ---- Every screen's states, in blocks by area: the area's name, and under it its screens, one below the other. A screen is a
// line: its name, and under that its states from left to right. An option with states of its own is a line too.
// `own`: over an area that is one screen of the same name there is only the hairline, as the screen says it already.
const B = { gap: 16, cap: 22, wrap: 22, name: 40, line: 40, head: 48, own: 12, area: 72 }
type Area = { name: string; screens: StateScreen[] }

// Every length a run of these can have, thinned out to a few: how tall a column, or how wide a row, may get.
function runs(sizes: number[], gap: number): number[] {
	const all = new Set<number>()
	sizes.forEach((_, i) => {
		let n = -gap
		for (let j = i; j < sizes.length; j++) all.add((n += gap + sizes[j]))
	})
	const sorted = [...all].sort((a, b) => a - b)
	const MOST = 40
	return sorted.length <= MOST ? sorted : Array.from({ length: MOST }, (_, i) => sorted[Math.round((i * (sorted.length - 1)) / (MOST - 1))])
}
// Consecutive things into runs no longer than `most`.
function cut(sizes: number[], gap: number, most: number): number[][] {
	const out: number[][] = []
	let n = 0
	sizes.forEach((size, i) => {
		if (!out.length || n + gap + size > most + 0.5) {
			out.push([i])
			n = size
		} else {
			out[out.length - 1].push(i)
			n += gap + size
		}
	})
	return out
}
const total = (sizes: number[], gap: number) => sizes.reduce((n, size) => n + gap + size, -gap)
// Blocks go one under the other into columns, and columns side by side into rows, always in reading order: the way that shows
// all of it largest in the free canvas.
function pack(blocks: Box[], gap: number, box: Box, oneColumn: boolean) {
	let best = { cols: [blocks.map((_, i) => i)], rows: [[0]] }
	let most = -1
	const heights = blocks.map((b) => b.h)
	for (const tall of oneColumn ? [Infinity] : runs(heights, gap)) {
		const cols = cut(heights, gap, tall)
		const widths = cols.map((c) => Math.max(...c.map((i) => blocks[i].w)))
		const tops = cols.map((c) => total(c.map((i) => heights[i]), gap))
		for (const wide of runs(widths, gap)) {
			const rows = cut(widths, gap, wide)
			const w = Math.max(...rows.map((r) => total(r.map((c) => widths[c]), gap)))
			const h = total(rows.map((r) => Math.max(...r.map((c) => tops[c]))), gap)
			const fit = Math.min(box.w / w, box.h / h) * (1 - 0.01 * rows.length)
			if (fit > most) [most, best] = [fit, { cols, rows }]
		}
	}
	return best
}

export function layoutStates(areas: Area[], box: Box, narrow: boolean): Layout {
	if (!areas.length) return noLayout('states')
	const count = areas.reduce((n, a) => n + a.screens.length, 0)
	const most = narrow ? 2 : 4
	const th = pageH(TILE_W)
	const linesOf = (a: Area) => a.screens.flatMap((s) => s.lines)
	const isOwn = (a: Area) => a.screens.length === 1 && a.screens[0].screen.name === a.name
	const headOf = (a: Area) => (isOwn(a) ? B.own : B.head)
	const build = (px: number) => {
		const k = px / TILE_W
		const u = (n: number) => n / k
		const pitch = TILE_W + u(B.gap)
		const drop = th + u(B.cap + B.wrap)
		const tallOf = (l: StateLine, wide: number) => u(B.name) + Math.ceil(l.tiles.length / wide) * drop - u(B.wrap)
		// A block is as wide as its longest line, and two tiles at least: a name has room, and a state that is asked for stands
		// beside the default.
		const wides = areas.map((a) => clamp(Math.max(...linesOf(a).map((l) => l.tiles.length)), 2, most))
		const blocks = areas.map((a, i) => ({ w: wides[i] * pitch - u(B.gap), h: u(headOf(a)) + total(linesOf(a).map((l) => tallOf(l, wides[i])), u(B.line)) }))
		const plan = pack(blocks, u(B.area), { w: box.w / k, h: box.h / k }, narrow)
		const tiles = new Map<string, Placed>()
		const heads: Head[] = []
		const rows: Row[] = []
		let [top, right, foot] = [0, 0, 0]
		for (const row of plan.rows) {
			let x = 0
			for (const c of row) {
				let y = top
				for (const i of plan.cols[c]) {
					heads.push({ id: areas[i].name, x, y: y + u(headOf(areas[i]) + B.name), w: blocks[i].w, own: isOwn(areas[i]) })
					y += u(headOf(areas[i]))
					for (const l of linesOf(areas[i])) {
						const first = y + u(B.name)
						l.tiles.forEach((t, n) => tiles.set(t.key, at(x + (n % wides[i]) * pitch, first + Math.floor(n / wides[i]) * drop, TILE_W, th)))
						y += tallOf(l, wides[i])
						rows.push({ id: l.id, x, y: first, w: blocks[i].w, bottom: y })
						y += u(B.line)
					}
					y += u(B.area - B.line)
				}
				foot = Math.max(foot, y - u(B.area))
				x += Math.max(...plan.cols[c].map((i) => blocks[i].w)) + u(B.area)
				right = Math.max(right, x - u(B.area))
			}
			top = foot + u(B.area)
		}
		return { k, tiles, heads, rows, w: right, h: foot }
	}
	// A tile opens at about 150px: its words can be read, and so can the page, roughly. A few screens that all fit get bigger ones.
	let g = build(narrow ? (box.w - (most - 1) * B.gap) / most : 150)
	if (!narrow && count <= 12)
		for (const px of [220, 200, 180, 165]) {
			const larger = build(px)
			if (larger.w * larger.k > box.w || larger.h * larger.k > box.h) continue
			g = larger
			break
		}
	return wrapLayout(`states ${g.rows.map((r) => r.id).join()}`, g.tiles, { x: 0, y: -OVER / g.k, w: g.w, h: g.h + OVER / g.k }, {
		openK: g.k,
		minK: narrow ? COLUMN_MIN : undefined,
		w: TILE_W,
		overview: true,
		heads: g.heads,
		rows: g.rows,
	})
}
