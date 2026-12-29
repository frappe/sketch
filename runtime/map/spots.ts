// A tile as a comment or a note names it (runtime/shared/tiles.ts): a page, an option of a set, a state, or a step of a user
// flow. The words are the ones the viewer has always saved, so a pin made on the first canvas is on its tile here.
import type { OptionSet, SetOption, StateLook } from '../record/types'
import type { TileRef, TileSpot } from '../shared/protocol'
import { slug } from './asks'
import { complete, model, optionAt, sets, stateAt, stateLines, type MapSet, type OptionAt, type StateLine } from './model'
import { recording } from './recording'
import { pickedFlow, state } from './store'
import type { View } from './link'

const ref = (kind: TileRef['kind'], page: string, more: Partial<TileRef> = {}): TileRef => ({ kind, view: '', page, group: '', groupKey: '', option: '', optionLabel: '', ...more })
const routeOf = (set: OptionSet) => model.value.screens.get(set.screen)?.route ?? set.page
export const screenSpot = (id: string): TileSpot | null => {
	const s = model.value.screens.get(id)
	return s ? { route: s.route, tile: ref('default', s.name, { optionLabel: 'Default' }) } : null
}
export const optionSpot = (set: MapSet, o: SetOption): TileSpot => ({ route: routeOf(set), tile: ref('set', set.where, { group: set.name, groupKey: set.key, option: o.value, optionLabel: o.label }) })
// A state of an option has the option in its key, `data@lead-card-compact`.
const optionKey = ({ set, option }: OptionAt) => `${set.key}-${slug(option.value)}`
const stateKey = (line: StateLine, key: string) => (line.option && !key.includes('@') ? `${key}@${optionKey(line.option)}` : key)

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
// Sets of two files can have one key, so an option that has gone from the pin's own page is not looked for on another. A set
// that is on several pages is recorded on one of them, and a pin from another page finds it there. The set of a state is in
// the end of its key.
function isAway(route: string, groupKey: string) {
	const recorded = recording.value?.map.sets ?? []
	const of = groupKey.slice(groupKey.indexOf('@') + 1)
	const key = groupKey.includes('@') ? recorded.map((s) => s.key).filter((k) => of.startsWith(`${k}-`)).sort((a, b) => b.length - a.length)[0] : of
	return !recorded.some((s) => s.key === key && routeOf(s) === route)
}
export function tilesOf({ route, tile }: TileSpot): At[] {
	const { kind, groupKey, option } = tile
	if (kind === 'step') {
		const flow = model.value.flows.find((f) => f.id === groupKey)
		if (!flow) return []
		// Two steps can have one name: `view` says which it was. A step that has another name now is the one in its place.
		const place = /^step-\d+$/.test(tile.view) ? Number(tile.view.slice('step-'.length)) : -1
		const named = flow.steps[place]?.name === option ? place : flow.steps.findIndex((s) => s.name === option)
		const i = named < 0 ? place : named
		return flow.steps[i] ? [{ view: 'flows', pick: flow.id, key: `step-${i}` }] : []
	}
	if (kind === 'set') {
		const found = sets.value.filter((s) => s.key === groupKey && s.options.some((o) => o.value === option))
		const set = found.find((s) => routeOf(s) === route) ?? (isAway(route, groupKey) ? found[0] : undefined)
		if (!set) return []
		const { pic } = set.options.find((o) => o.value === option)!
		const line = stateLines.value.find((l) => l.option?.option.pic === pic)
		return [{ view: 'variants', pick: set.id, key: pic }, ...(line ? [{ view: 'states' as const, pick: line.screen.id, key: `st:${pic}` }] : [])]
	}
	const screen = [...model.value.screens.values()].find((s) => s.route === route)
	if (kind === 'default') return screen ? [{ view: 'screens', pick: '', key: screen.id }, { view: 'states', pick: screen.id, key: `st:${screen.id}` }] : []
	const here = stateLines.value.filter((l) => l.screen.route === route)
	// A set is on one screen here, and a pin on a state of its option can be from another page that draws it.
	const there = isAway(route, groupKey) ? stateLines.value.filter((l) => l.option && !here.includes(l)) : []
	for (const line of [...here, ...there]) {
		const like = (l: StateLook) => here.includes(line) && groupKey === (line.option ? `${base(l.key)}@${optionKey(line.option)}` : base(l.key))
		const is = (l?: StateLook) => l?.option === option && (stateKey(line, l.key) === groupKey || like(l))
		const t = line.tiles.find((t) => is(t.look)) ?? (line.same.some(is) ? line.tiles[0] : undefined)
		if (t) return [{ view: 'states', pick: line.screen.id, key: t.key }]
	}
	return []
}

// Whether the canvas still has the tile: null while it cannot say. A recording lists a user flow only when it could play it, so
// one that lacks a step does not say that the step has gone.
export function exists(spot: TileSpot): boolean | null {
	if (tilesOf(spot).length) return true
	const { route, tile } = spot
	const { kind, groupKey } = tile
	if (kind === 'step' || !model.value.screens.size || !complete.value) return null
	// A state of an option stands while that option does.
	return kind === 'state' && stateLines.value.some((l) => l.option && (l.screen.route === route || isAway(route, groupKey)) && groupKey.endsWith(`@${optionKey(l.option)}`))
}
