// A flow as the map draws it: the main path on the first row, and a row under it for each other path of a decision.
import { letter } from '../record/nos'
import type { Flow, Path } from '../record/types'

export type Decision = { after: number; question: string; first: string; paths: (Path & { row: number })[] }
export type Shape = {
	// How many steps are on the main path.
	main: number
	// What each step is called: "1", "2", and "5a", "5b" for the other paths of the decision after step 5 (as `names` in
	// runtime/record/flows.ts, which the problems of a flow use).
	nos: string[]
	// The row of each step; -1 for one that no path has.
	rows: number[]
	decisions: Decision[]
	// The steps in reading order: the main path to its end, then the other paths.
	order: number[]
	rowCount: number
}

export function shapeOf(flow: Flow): Shape {
	const nos = flow.steps.map((_, i) => String(i + 1))
	const rows: number[] = flow.steps.map((_, i) => (i < flow.main ? 0 : -1))
	const forks = [...flow.forks].sort((a, b) => a.after - b.after)
	// The rows go down in the order of the decisions. A path so long that it reaches under a later decision would stand in
	// the way of the line down from there: then the last decision has the first row, and every line has its way free.
	const crosses = forks.some((f, n) => forks.slice(n + 1).some((later) => f.paths.some((p) => p.count > later.after - f.after)))
	const rowOf = new Map<Path, number>()
	let row = 0
	for (const f of crosses ? [...forks].reverse() : forks) for (const p of f.paths) rowOf.set(p, ++row)
	const decisions = forks
		.map((fork) => {
			let n = 0
			const paths = fork.paths.map((path) => {
				const row = rowOf.get(path)!
				for (let i = path.from; i < path.from + path.count; i++) {
					nos[i] = `${fork.after + 1}${letter(n++)}`
					rows[i] = row
				}
				return { ...path, row }
			})
			return { after: fork.after, question: fork.question, first: fork.first, paths }
		})
	const order = [...Array.from({ length: flow.main }, (_, i) => i), ...decisions.flatMap((d) => d.paths.flatMap((p) => Array.from({ length: p.count }, (_, i) => p.from + i)))]
	return { main: flow.main, nos, rows, decisions, order, rowCount: row + 1 }
}

// The steps that can follow a step, the main way first. `back`: the step is one the path returns to.
export function waysOn(shape: Shape, step: number): { step: number; back: boolean }[] {
	const paths = shape.decisions.flatMap((d) => d.paths.map((p) => ({ ...p, after: d.after })))
	if (step < shape.main) {
		const others = paths.filter((p) => p.after === step)
		return [
			...(step + 1 < shape.main ? [{ step: step + 1, back: false }] : []),
			...others.flatMap((p) => (p.count ? [{ step: p.from, back: false }] : p.back !== undefined ? [{ step: p.back, back: true }] : [])),
		]
	}
	const own = paths.find((p) => step >= p.from && step < p.from + p.count)
	if (!own) return []
	if (step + 1 < own.from + own.count) return [{ step: step + 1, back: false }]
	return own.back !== undefined ? [{ step: own.back, back: true }] : []
}

// One step on, or back, along the path a step is on: the main path runs to its end, and another one from the step it leaves
// to the step it goes back to, if it does.
export function along(shape: Shape, step: number, by: 1 | -1): number | null {
	if (by === 1) {
		const ways = waysOn(shape, step)
		return (step < shape.main ? ways.find((w) => !w.back) : ways[0])?.step ?? null
	}
	if (step < shape.main) return step ? step - 1 : null
	const fork = shape.decisions.find((d) => d.paths.some((p) => p.from === step))
	return fork ? fork.after : step - 1
}

const some = (n: number, what: string) => `${n} ${what}${n === 1 ? '' : 's'}`
// "8 steps · 1 decision"
export const countText = (flow: { steps: unknown[]; shape: Shape }) =>
	[some(flow.steps.length, 'step'), ...(flow.shape.decisions.length ? [some(flow.shape.decisions.length, 'decision')] : [])].join(' · ')
