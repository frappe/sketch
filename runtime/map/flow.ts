// The layout of one flow: its main path in a straight row, a row under it for each other path of a decision, and the room
// its words take. The words keep a readable size on screen, so the rows stand further apart the further out the canvas is:
// the store hands that room to FlowView.vue at every step of a zoom.
import type { Step } from '../record/types'
import type { Shape } from './shape'
import { TYPE, U_FLOW, noLayout, pageH, worldFont, type FlowGeo, type Layout, type Rect } from './layout'

const TILE_W = 272
const TILE_H = pageH(TILE_W)
export const ROW_GAP = 64
// Where a path leaves a decision's box: down, round a corner of this size, and along to its first step.
export const BRANCH = { r: 14, run: 56, box: 28 }
// The lines and the spaces between the words, in the size of the text they belong to.
export const TX = { line: 1.4, titleLine: 1.35, gap: 0.45, screenPad: 0.3, titleGap: 0.15, titleToRow: 1.4, headGap: 0.6, noteGap: 0.5, goalWidth: 62 }
// The scale the gaps and boxes are sized at: 36%, where the words are still read without trouble.
const REF_K = 0.72

// How wide a text is at the size `px`, measured on a canvas in the page's own font.
const widths = new Map<string, number>()
const ctx = document.createElement('canvas').getContext('2d')!
function textWidth(text: string, px: number, weight = 400) {
	const key = weight + text
	let w = widths.get(key)
	if (w === undefined) {
		ctx.font = `${weight} 100px InterVar, Inter, system-ui, sans-serif`
		widths.set(key, (w = ctx.measureText(text).width / 100))
	}
	return w * px
}
// The narrowest a text can be on two lines.
function halfWidth(text: string, px: number, weight: number) {
	const words = text.split(' ')
	const cuts = words.slice(1).map((_, i) => Math.max(textWidth(words.slice(0, i + 1).join(' '), px, weight), textWidth(words.slice(i + 1).join(' '), px, weight)))
	return Math.min(textWidth(text, px, weight), ...cuts)
}

export const stepName = (shape: Shape, steps: Step[], i: number) => `${shape.nos[i]} · ${steps[i].name}`

export function layoutFlow(flow: { id: string; name: string; goal: string; steps: Step[] }, shape: Shape): Layout {
	const key = `flow-${flow.id}-${flow.steps.length}-${shape.rowCount}`
	if (!shape.main) return noLayout(key)
	const small = worldFont(TYPE.small, REF_K)
	const boxOf = (question: string) => Math.min(TILE_W, Math.max(96, Math.ceil(textWidth(question, small, 500) + BRANCH.box)))
	const decisionAfter = new Map(shape.decisions.map((d) => [d.after, d]))
	// One gap for every step: the longest label that sits in one, and 16 on each side. The first step of a path has its
	// label on the way out of the decision instead. Neither a gap nor a box is wider than a tile: a longer text is cut.
	const labels = [
		...flow.steps.slice(1, shape.main).filter((_, i) => !decisionAfter.has(i)).map((s) => s.label),
		...shape.decisions.flatMap((d) => [d.first, ...d.paths.flatMap((p) => flow.steps.slice(p.from + 1, p.from + p.count).map((s) => s.label))]),
	]
	const gap = Math.min(TILE_W, Math.max(72, Math.ceil(Math.max(0, ...labels.map((t) => textWidth(t, small))) + 32)))

	const tiles: Layout['tiles'] = new Map()
	const row: FlowGeo['row'] = new Map()
	const put = (step: number, x: number, r: number) => {
		const body = { x, y: 0, w: TILE_W, h: TILE_H }
		tiles.set(`step-${step}`, { body, cell: body })
		row.set(`step-${step}`, r)
	}
	const mainX: number[] = []
	for (let i = 0, x = 0; i < shape.main; i++) {
		mainX.push(x)
		put(i, x, 0)
		const d = decisionAfter.get(i)
		x += TILE_W + gap + (d ? boxOf(d.question) + gap : 0)
	}
	const decisions = shape.decisions.map((d) => {
		const boxW = boxOf(d.question)
		const x = mainX[d.after] + TILE_W + gap + boxW / 2
		for (const p of d.paths) for (let i = 0; i < p.count; i++) put(p.from + i, x + BRANCH.run + i * (TILE_W + gap), p.row)
		return { ...d, x, boxW }
	})

	// From which scale the words have room. A name may run into the gap after its tile, up to 12px short of the next one; on
	// its own it may take two lines. From 40% the words are always all there, and what is too long is cut with a tooltip.
	const names = flow.steps.map((_, i) => stepName(shape, flow.steps, i))
	const pitch = TILE_W + gap
	const oneLine = (Math.max(...names.map((t) => textWidth(t, 11, 500))) + 12) / pitch
	const label = (Math.max(0, ...labels.map((t) => textWidth(t, 11))) + 16) / gap
	const full = Math.min(0.4 * U_FLOW, Math.max(oneLine, label, 0.5))
	const geo: FlowGeo = {
		gap,
		tw: TILE_W,
		th: TILE_H,
		rowCount: shape.rowCount,
		row,
		notes: flow.steps.some((s) => s.note),
		full,
		names: Math.min(full, (Math.max(...names.map((t) => halfWidth(t, 11, 500))) + 12) / pitch),
		x: 0,
		right: Math.max(...[...tiles.values()].map((t) => t.body.x + TILE_W), ...decisions.map((d) => d.x + d.boxW / 2)),
		ends: Array.from({ length: shape.rowCount }, (_, r) => shape.rows.lastIndexOf(r))
			.filter((i) => tiles.has(`step-${i}`))
			.map((i) => ({ x: tiles.get(`step-${i}`)!.body.x, text: names[i] })),
		title: { name: flow.name, goal: flow.goal },
		decisions,
	}
	return { ...noLayout(key), kind: 'flow', tiles, bounds: flowBounds(geo, 0.4 * U_FLOW), flow: geo }
}

// How much of its words a flow shows at scale k: all of them (2), only the names on up to two lines (1), or none (0). A
// level goes as a whole, for every step at once, when its longest text would touch the next one.
export const flowLevel = (g: FlowGeo, k: number) => (k >= g.full - 1e-6 ? 2 : k >= g.names - 1e-6 ? 1 : 0)
// The room the words take above and under a row's tiles, and from one row's tiles to the next row's, at scale k.
export function flowRoom(g: FlowGeo, k: number) {
	const body = worldFont(TYPE.body, k)
	const small = worldFont(TYPE.small, k)
	const level = flowLevel(g, k)
	const above = level === 2 ? small * (TX.line + TX.screenPad) + body * (TX.headGap + TX.line + TX.gap) : level === 1 ? body * (TX.line * 2 + TX.gap) : 0
	const below = level === 2 && g.notes ? small * (TX.noteGap + TX.line * 2) : 0
	return { above, below, pitch: g.th + ROW_GAP + above + below }
}
// All a flow covers at scale k: its tiles, the words that go with them, and its title, which is cut where it has no more
// than `room`.
export function flowBounds(g: FlowGeo, k: number, room = Infinity): Rect {
	const { above, below, pitch } = flowRoom(g, k)
	const body = worldFont(TYPE.body, k)
	const goal = worldFont(TYPE.goal, k)
	const title = worldFont(TYPE.title, k)
	const wide = Math.min(room, TX.goalWidth * goal)
	const goalLines = !g.title.goal ? 0 : textWidth(g.title.goal, goal) > wide ? 2 : 1
	const top = above + title * TX.titleLine + (goalLines ? goal * (TX.titleGap + TX.line * goalLines) : 0) + body * TX.titleToRow
	const ends = flowLevel(g, k) === 2 ? g.ends.map((e) => e.x + Math.min(g.tw + g.gap, textWidth(e.text, body, 500))) : []
	const right = Math.max(g.right, ...ends, g.x + Math.min(wide, Math.max(textWidth(g.title.name, title, 600), textWidth(g.title.goal, goal))))
	return { x: g.x, y: -top, w: right - g.x, h: top + (g.rowCount - 1) * pitch + g.th + below }
}
