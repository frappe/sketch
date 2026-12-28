// A tile as a comment or a note names it (runtime/shared/tiles.ts): a page, an option of a set, a state, or a step of a user
// flow. The words are the ones the viewer has always saved, so a pin made on the first canvas is on its tile here.
import type { SetOption, StateLook } from '../record/types'
import type { CanvasPage, TileRef, TileSpot } from '../shared/protocol'
import { slug } from './asks'
import { complete, model, optionAt, sets, stateAt, stateLines, type MapSet, type StateLine } from './model'
import { pickedFlow, state } from './store'
import type { View } from './link'

const ref = (kind: TileRef['kind'], page: string, more: Partial<TileRef> = {}): TileRef => ({ kind, view: '', page, group: '', groupKey: '', option: '', optionLabel: '', ...more })
const routeOf = (set: MapSet) => model.value.screens.get(set.screen)?.route ?? set.page
export const screenSpot = (id: string): TileSpot | null => {
	const s = model.value.screens.get(id)
	return s ? { route: s.route, tile: ref('default', s.name, { optionLabel: 'Default' }) } : null
}
export const optionSpot = (set: MapSet, o: SetOption): TileSpot => ({ route: routeOf(set), tile: ref('set', set.where, { group: set.name, groupKey: set.key, option: o.value, optionLabel: o.label }) })
// A state of an option has the option in its key, `data@lead-card-compact`.
const stateKey = (line: StateLine, key: string) => (line.option && !key.includes('@') ? `${key}@${line.option.set.key}-${slug(line.option.option.value)}` : key)

export function spotOf(key: string, view = state.view): TileSpot | null {
	if (view === 'screens') return screenSpot(key)
	if (view === 'flows') {
		const flow = pickedFlow.value
		const step = flow?.steps[Number(key.slice('step-'.length))]
		if (!flow || !step) return null
		const screen = model.value.screens.get(step.screen)
		return { route: screen?.route ?? step.path, tile: ref('step', screen?.name ?? '', { view: key, group: flow.name, groupKey: flow.id, option: step.name, optionLabel: step.name }) }
	}
	if (view === 'variants') {
		const at = optionAt(key)
		return at ? optionSpot(at.set, at.option) : null
	}
	const at = stateAt(key)
	if (!at) return null
	const { line, tile } = at
	if (tile.look) return { route: line.screen.route, tile: ref('state', line.screen.name, { group: tile.look.name, groupKey: stateKey(line, tile.look.key), option: tile.look.option, optionLabel: tile.name }) }
	return line.option ? optionSpot(line.option.set, line.option.option) : screenSpot(line.screen.id)
}

// Every tile a pin is on, the one to open it at first.
export type At = { view: View; pick: string; key: string }
const base = (key: string) => key.split('@')[0]
export function tilesOf({ route, tile }: TileSpot): At[] {
	const { kind, groupKey, option } = tile
	if (kind === 'step') {
		const flow = model.value.flows.find((f) => f.id === groupKey)
		if (!flow) return []
		// Two steps can have one name: `view` says which it was.
		const hint = Number(tile.view.slice('step-'.length))
		const i = flow.steps[hint]?.name === option ? hint : flow.steps.findIndex((s) => s.name === option)
		return i < 0 ? [] : [{ view: 'flows', pick: flow.id, key: `step-${i}` }]
	}
	if (kind === 'set') {
		const found = sets.value.filter((s) => s.key === groupKey && s.options.some((o) => o.value === option))
		const set = found.find((s) => routeOf(s) === route) ?? found[0]
		if (!set) return []
		const { pic } = set.options.find((o) => o.value === option)!
		const line = stateLines.value.find((l) => l.option?.option.pic === pic)
		return [{ view: 'variants', pick: set.id, key: pic }, ...(line ? [{ view: 'states' as const, pick: line.screen.id, key: `st:${pic}` }] : [])]
	}
	const screen = [...model.value.screens.values()].find((s) => s.route === route)
	if (kind === 'default') return screen ? [{ view: 'screens', pick: '', key: screen.id }, { view: 'states', pick: screen.id, key: `st:${screen.id}` }] : []
	const lines = stateLines.value.filter((l) => l.screen.route === route)
	for (const line of lines) {
		const is = (l?: StateLook) => l?.option === option && (stateKey(line, l.key) === groupKey || (!!line.option === groupKey.includes('@') && base(l.key) === base(groupKey)))
		const t = line.tiles.find((t) => is(t.look)) ?? (line.same.some(is) ? line.tiles[0] : undefined)
		if (t) return [{ view: 'states', pick: line.screen.id, key: t.key }]
	}
	return []
}

// The recording as the shell's own lists read it: which tiles there are, to tell a comment whose tile has gone. A set is on
// one screen here, and a pin made on another page that draws it is on it too.
export function pagesOf(): CanvasPage[] | null {
	const screens = [...model.value.screens.values()]
	if (!screens.length || !complete.value) return null
	const routes = [...new Set([...screens.map((s) => s.route), ...sets.value.map(routeOf)])]
	return routes.map((path, i) => {
		const lines = stateLines.value.filter((l) => l.screen.route === path)
		return {
			path,
			title: screens.find((s) => s.route === path)?.name ?? path,
			sets: sets.value.filter((s) => routeOf(s) === path).map((s) => ({ key: s.key, options: s.options.map((o) => o.value), also: routes })),
			// The first of a switch's options is the default, which is the page's own tile.
			states: lines.flatMap((l) => {
				const looks = [...l.tiles.flatMap((t) => t.look ?? []), ...l.same]
				return [...new Set(looks.map((x) => x.key))].map((key) => ({ key: stateKey(l, key), options: ['', ...looks.filter((x) => x.key === key).map((x) => x.option)] }))
			}),
			ofs: lines.flatMap((l) => (l.option ? [`${l.option.set.key}-${slug(l.option.option.value)}`] : [])),
			steps: i ? [] : model.value.flows.map((f) => ({ key: f.id, options: f.steps.map((s) => s.name) })),
		}
	})
}
