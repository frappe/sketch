// A set where an option is a take on another one, open on its own: a tree, each round under the one it came from, with the
// options that have nothing to do with it in a grid on its left. The map of the screens has the same lines.
import { inRows, largest, opened, pageOfSet, placeAt, tilesOf, W, type Box } from './grid'
import { NAME, TILE_W, type Layout, type Placed } from './layout'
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

// Null when no option branches from another one.
export function layoutTree(set: MapSet, box: Box): Layout | null {
	const top = treeOf(set.options)
	const families = top.filter(isFamily)
	if (!families.length) return null

	const rest = top.filter((n) => !isFamily(n))
	const { most } = pageOfSet(set)
	const rounds = Math.max(...families.map(roundsOf))
	// All of it, on screen, with tiles for a largest option that is `size` wide and the rest in `cols` columns.
	const measure = (size: number, cols: number) => {
		const all = tilesOf(set, size / set.frame.w, NAME.over)
		const tileOf = new Map(set.options.map((o, i) => [o, all[i]]))
		const tile = (n: Node) => tileOf.get(n.o)!
		// Side by side, each as wide as itself or as what branches from it.
		const across = (row: Node[]): number => row.reduce((w, n, i) => w + roomOf(n) + (i ? between(row[i - 1], n) : 0), 0)
		const roomOf = (n: Node) => Math.max(tile(n).cell, across(n.kids))
		// The tops of a round are in line, under the tallest of the one before.
		const tops = [0]
		for (let [round, n] = [families, 1]; n <= rounds; n++) {
			tops.push(tops[n - 1] + Math.max(...round.map((m) => tile(m).h)) + GAP.round + W.name)
			round = round.flatMap((m) => m.kids)
		}
		const grid = inRows(rest.map(tile), W.gap, W.name + W.gap, Infinity, cols)
		const start = rest.length ? grid.w + GAP.family : 0
		return { tile, across, roomOf, tops, grid, start, w: start + across(families), h: Math.max(grid.h, tops[rounds] - GAP.round - W.name) }
	}
	// The width of a tile that shows all of it.
	const sizeAt = (cols: number) =>
		largest(most, (size) => {
			const { w, h } = measure(size, cols)
			return w <= box.w && h + W.title + W.name <= box.h
		})
	let cols = 1
	for (let c = 2; c <= rest.length; c++) if (sizeAt(c) > sizeAt(cols) + 0.5) cols = c
	// One that is too large for that opens at its top left, at a size its options can be read at.
	const size = Math.max(sizeAt(cols), Math.min(LEAST, most))
	const k = size / TILE_W
	const { tile, across, roomOf, tops, grid, start, w, h } = measure(size, cols)

	const tiles = new Map<string, Placed>()
	const place = (n: Node, x: number, y: number) => tiles.set(n.o.pic, placeAt({ x, y }, tile(n), k))
	rest.forEach((n, i) => place(n, grid.spots[i].x, grid.spots[i].y))

	const paths: string[] = []
	// In the middle of `room` from `left`, and as far to the left of that as its name needs.
	const spotIn = (n: Node, left: number, room: number) => Math.max(left, Math.min(left + room - tile(n).cell, left + (room - tile(n).w) / 2))
	// The row is in the middle of the room `wide` from `left`. An option stands over the middle of what branches from it. Says
	// where a line to each of them ends: in its middle, or straight down `from` the one tile over it.
	function lay(row: Node[], left: number, wide: number, round: number, from = NaN): number[] {
		const alone = row.length === 1
		if (!alone) left += (wide - across(row)) / 2
		return row.map((n, i) => {
			if (i) left += between(row[i - 1], n)
			const room = alone ? wide : roomOf(n)
			const x = spotIn(n, left, room)
			const middle = x + tile(n).w / 2
			place(n, x, tops[round])
			if (isFamily(n)) {
				const ends = lay(n.kids, left, room, round + 1, middle)
				const names = tops[round + 1] - W.name
				paths.push(forks(middle / k, (tops[round] + tile(n).h + GAP.line) / k, (names - GAP.round / 2) / k, (names - GAP.line) / k, ends.map((end) => end / k), GAP.corner / k))
			}
			left += room
			return alone && Math.abs(from - middle) < tile(n).w / 2 - GAP.corner ? from : middle
		})
	}
	lay(families, start, across(families), 0)

	const key = `tree ${set.id} ${set.options.map((o) => `${o.pic}<${o.from ?? ''}`).join()}`
	return { ...opened(key, tiles, [{ id: set.id, x: 0, y: 0, w: w / k, bottom: h / k }], w / k, k, box), tree: paths.join('') }
}

// Down from (x, y), across at `mid`, and down to each of `ends` at `bottom`.
function forks(x: number, y: number, mid: number, bottom: number, ends: number[], r: number): string {
	return ends
		.map((end) => {
			const turn = Math.min(r, Math.abs(end - x) / 2, bottom - mid)
			if (turn < 0.5) return `M${x} ${y}V${bottom}`
			const to = Math.sign(end - x)
			return `M${x} ${y}V${mid - turn}Q${x} ${mid} ${x + to * turn} ${mid}H${end - to * turn}Q${end} ${mid} ${end} ${mid + turn}V${bottom}`
		})
		.join('')
}
