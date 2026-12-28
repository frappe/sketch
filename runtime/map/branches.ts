// A set where an option is a take on another one, open on its own: a tree, each round under the one it came from, with the
// options that have nothing to do with it in a grid on its left. The map of the screens has the same lines.
import { opened, pageOfSet, W, type Box } from './grid'
import { TILE_W, type Layout, type Placed } from './layout'
import { originOf, type MapSet } from './model'
import type { SetOption } from '../record/types'

// On screen at the scale it opens at. `round`: from a tile down to the names of what branches from it.
const GAP = { family: 48, round: 44, line: 4, corner: 8 }
// The narrowest a tile gets for the whole tree to show.
const LEAST = 150

type Node = { o: SetOption; kids: Node[] }
// The options at the top. Of two that name each other neither is under the other.
function treeOf(options: SetOption[]): Node[] {
	const up = new Map(options.map((o) => [o, originOf(options, o)]))
	const loops = (o: SetOption) => {
		let at = up.get(o)
		for (let n = 0; at && n < options.length; n++, at = up.get(at)) if (at === o) return true
		return false
	}
	const nodes = new Map(options.map((o) => [o, { o, kids: [] as Node[] }]))
	return options.flatMap((o) => {
		const parent = !loops(o) && up.get(o)
		if (!parent) return [nodes.get(o)!]
		nodes.get(parent)!.kids.push(nodes.get(o)!)
		return []
	})
}

const isFamily = (n: Node) => n.kids.length > 0
const between = (a: Node, b: Node) => (isFamily(a) || isFamily(b) ? GAP.family : W.gap)
const roundsOf = (n: Node): number => 1 + Math.max(0, ...n.kids.map(roundsOf))
// How wide some of them are side by side, each as wide as what branches from it: so many tiles, and so much between them.
function across(row: Node[]): { tiles: number; gaps: number } {
	return row.reduce(
		(sum, n, i) => {
			const own = isFamily(n) ? across(n.kids) : { tiles: 1, gaps: 0 }
			return { tiles: sum.tiles + own.tiles, gaps: sum.gaps + own.gaps + (i ? between(row[i - 1], n) : 0) }
		},
		{ tiles: 0, gaps: 0 },
	)
}

// Null when no option branches from another one.
export function layoutTree(set: MapSet, box: Box): Layout | null {
	const top = treeOf(set.options)
	const families = top.filter(isFamily)
	if (!families.length) return null

	const rest = top.filter((n) => !isFamily(n))
	const { ratio, most } = pageOfSet(set)
	const wide = across(families)
	const rounds = Math.max(...families.map(roundsOf))
	// The width of a tile that shows all of it, with the rest in `cols` columns.
	const sizeAt = (cols: number) => {
		const lines = cols && Math.ceil(rest.length / cols)
		const besideIt = cols ? (cols - 1) * W.gap + GAP.family : 0
		return Math.min(
			most,
			(box.w - wide.gaps - besideIt) / (wide.tiles + cols),
			(box.h - W.title - W.name - (rounds - 1) * (GAP.round + W.name)) / rounds / ratio,
			lines ? (box.h - W.title - W.name - (lines - 1) * (W.gap + W.name)) / lines / ratio : most,
		)
	}
	let cols = rest.length && 1
	for (let c = 2; c <= rest.length; c++) if (sizeAt(c) > sizeAt(cols) + 0.5) cols = c
	// One that is too large for that opens at its top left, at a size its options can be read at.
	const k = Math.max(sizeAt(cols), Math.min(LEAST, most)) / TILE_W
	const u = (px: number) => px / k
	const h = TILE_W * ratio

	const tiles = new Map<string, Placed>()
	const place = (n: Node, x: number, y: number) => {
		const body = { x, y, w: TILE_W, h }
		tiles.set(n.o.pic, { body, cell: body })
	}
	rest.forEach((n, i) => place(n, (i % cols) * (TILE_W + u(W.gap)), Math.floor(i / cols) * (h + u(W.name + W.gap))))

	const paths: string[] = []
	const widthOf = (row: Node[]) => across(row).tiles * TILE_W + u(across(row).gaps)
	// `left`: where the room of this row starts. An option stands over the middle of what branches from it.
	function lay(row: Node[], left: number, y: number) {
		row.forEach((n, i) => {
			if (i) left += u(between(row[i - 1], n))
			const room = isFamily(n) ? widthOf(n.kids) : TILE_W
			const middle = left + room / 2
			place(n, middle - TILE_W / 2, y)
			if (isFamily(n)) {
				const next = y + h + u(GAP.round + W.name)
				lay(n.kids, left, next)
				const ends = n.kids.map((kid) => tiles.get(kid.o.pic)!.body.x + TILE_W / 2)
				paths.push(forks(middle, y + h + u(GAP.line), next - u(W.name + GAP.line), ends, u(GAP.corner)))
			}
			left += room
		})
	}
	const start = rest.length ? cols * TILE_W + u((cols - 1) * W.gap + GAP.family) : 0
	lay(families, start, 0)

	const w = start + widthOf(families)
	const bottom = Math.max(...[...tiles.values()].map((t) => t.body.y + h))
	const key = `tree ${set.id} ${set.options.map((o) => `${o.pic}<${o.from ?? ''}`).join()}`
	return { ...opened(key, tiles, [{ id: set.id, x: 0, y: 0, w, bottom }], w, k, box), tree: paths.join('') }
}

// Down from (x, y), across, and down to each of `ends` at `bottom`.
function forks(x: number, y: number, bottom: number, ends: number[], r: number): string {
	const mid = (y + bottom) / 2
	return ends
		.map((end) => {
			const turn = Math.min(r, Math.abs(end - x) / 2, (bottom - y) / 2)
			if (turn < 0.5) return `M${x} ${y}V${bottom}`
			const to = Math.sign(end - x)
			return `M${x} ${y}V${mid - turn}Q${x} ${mid} ${x + to * turn} ${mid}H${end - to * turn}Q${end} ${mid} ${end} ${mid + turn}V${bottom}`
		})
		.join('')
}
