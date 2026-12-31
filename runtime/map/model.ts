// The recording, as the canvas and the panel read it: the screens by area, the flows, the sets of variants in the order of
// the sitemap, and the states of each screen.
import { computed } from 'vue'
import { linkTo } from '../record/address'
import type { OptionSet, Rect4, Screen, SetOption, StateLook } from '../record/types'
import { askKey, asks, slug } from './asks'
import { editedSets, isEdited } from './edits'
import { PAGE, type Rect } from './layout'
import { recording, status } from './recording'
import { shapeOf } from './shape'
import { readingOrder } from './sitemap'

export const model = computed(() => {
	const map = recording.value?.map
	const screens = new Map<string, Screen>((map?.screens ?? []).map((s) => [s.id, s]))
	return {
		home: map?.home ?? '',
		screens,
		areas: readingOrder(screens, map?.areas ?? [], map?.home ?? ''),
		links: map?.links ?? [],
		flows: (map?.flows ?? []).map((f) => ({ ...f, shape: shapeOf(f) })),
	}
})
export type MapFlow = (typeof model.value.flows)[number]
// Options and states are still being drawn. A recording that was cut short says `pending` too, with nobody at work on it.
export const pending = computed(() => !!recording.value?.map.pending && status.value.recording)
// The recording says which options and states there are: one made before they were drawn does not, nor does one the time ran
// out on.
export const complete = computed(() => {
	const map = recording.value?.map
	return !!map?.sets && !!map.states && !map.pending && !map.unfinished
})

// A screen's place in the sitemap's order. What is on no screen comes last.
const rank = computed(() => new Map(model.value.areas.flatMap((a) => a.ids).map((id, i) => [id, i])))
const rankOf = (id: string) => rank.value.get(id) ?? Infinity

// ---- Variants
// `frame`: what its tiles show, in the page's own pixels: the part the set is with 24px round it, as the recorder draws it,
// or the whole page.
export type MapSet = OptionSet & { where: string; frame: Rect; isPart: boolean }
export const PART_EDGE = 24
// Options are drawn by the size of the largest one, and that is the largest there was since the canvas was opened: when it is
// deleted, the others do not grow.
const largest = new Map<string, { w: number; h: number }>()
function frameOf({ id, part, options }: OptionSet): Rect {
	if (!part) return { x: 0, y: 0, ...PAGE }
	const [x, y, w, h] = part
	// Each on a picture as large as the largest needs, and not cut out of the page.
	if (options.some((o) => o.part)) {
		const was = largest.get(id)
		const size = { w: Math.max(w + 2 * PART_EDGE, was?.w ?? 0), h: Math.max(h + 2 * PART_EDGE, was?.h ?? 0) }
		largest.set(id, size)
		return { x: x - PART_EDGE, y: y - PART_EDGE, ...size }
	}
	return onPage(part)
}
// Where that is on the picture of the page.
export function onPage([x, y, w, h]: Rect4): Rect {
	const [l, t] = [Math.max(0, x - PART_EDGE), Math.max(0, y - PART_EDGE)]
	return { x: l, y: t, w: Math.max(16, Math.min(PAGE.w, x + w + PART_EDGE) - l), h: Math.max(16, Math.min(Math.max(PAGE.h, y + h), y + h + PART_EDGE) - t) }
}
// Every option of it is shown at its own size, and not all in the same area of the page.
export const isFitted = (set: MapSet) => set.isPart && set.options.some((o) => o.part)
const round = ([x, y, w, h]: Rect4, by: number): Rect => ({ x: x - by, y: y - by, w: w + 2 * by, h: h + 2 * by })
// What the tile of an option shows, in the page's own pixels. A card is its own box, and has nothing of ours round it.
export const shownOf = (set: MapSet, o: SetOption): Rect => (set.isPart && o.part ? round(o.part, o.card ? 0 : PART_EDGE) : set.frame)
// What the picture of that part has on it: it is as large as the largest option needs, and a card's has room for its shadow
// (checkd/record-lib.mjs `SHADOW`).
const SHADOW = 64
export function pictureOf(set: MapSet, o: SetOption): Rect {
	if (!set.part || !o.part) return set.frame
	return round([o.part[0], o.part[1], set.part[2], set.part[3]], o.card ? SHADOW : PART_EDGE)
}
// The option another one is a take on, by its value or as its name is written.
export const originOf = (options: SetOption[], o: SetOption) => (o.from ? options.find((x) => x !== o && (x.value === o.from || slug(x.label) === slug(o.from))) : undefined)
// A take on another option comes right after it.
function inOrder(options: SetOption[]): SetOption[] {
	const out: SetOption[] = []
	const add = (o: SetOption) => {
		if (out.includes(o)) return
		out.push(o)
		options.filter((x) => originOf(options, x) === o).forEach(add)
	}
	options.filter((o) => !originOf(options, o)).forEach(add)
	// Two that name each other hang under nothing.
	options.forEach(add)
	return out
}
// The recording gives the default a plain address. One that was the default until a moment ago needs its own.
const addressOf = (set: OptionSet, o: SetOption, path: string) => (path && isEdited(set.id) && !o.isDefault ? linkTo(path, 'v', set.key, o.value) : path)
export const sets = computed<MapSet[]>(() =>
	editedSets(recording.value?.map.sets ?? [])
		// One option is no choice. One that was cut down to it here stays in sight until the next recording.
		.filter((s) => s.options.length > 1 || (s.options.length && isEdited(s.id)))
		.map((s) => ({ ...s, options: inOrder(s.options).map((o) => ({ ...o, path: addressOf(s, o, o.path) })), where: model.value.screens.get(s.screen)?.name ?? s.page, frame: frameOf(s), isPart: !!s.part }))
		.sort((a, b) => rankOf(a.screen) - rankOf(b.screen) || 0),
)
// A page may open on another option than it was drawn with, until a recording of the prototype as it is now is there.
export const isTurned = computed(() => (recording.value?.map.sets ?? []).some((was) => sets.value.some((s) => s.id === was.id && defaultOf(s).value !== defaultOf(was).value)))
// None of its options is on a page (runtime/record/views.ts): a leftover of the code, or for a page that is switched off. It
// is named at the end of the list and takes no room on the canvas. An option that could not be drawn is another matter.
export const isUnused = (set: OptionSet) => !pending.value && set.options.every((o) => o.reason === 'no-page')
export type OptionAt = { set: MapSet; option: SetOption }
const options = computed(() => new Map<string, OptionAt>(sets.value.flatMap((set) => set.options.map((option) => [option.pic, { set, option }] as const))))
export const optionAt = (key: string | null) => options.value.get(key ?? '')
export const defaultOf = (set: OptionSet) => set.options.find((o) => o.isDefault) ?? set.options[0]
export const findSet = (name: string) => sets.value.find((s) => [s.id, s.id.replace(/^var:/, ''), s.key, s.name].includes(name))

function groupBy<T>(all: T[], key: (x: T) => string) {
	const groups = new Map<string, T[]>()
	for (const x of all) groups.set(key(x), [...(groups.get(key(x)) ?? []), x])
	return groups
}

// ---- States
// `of`: the switch it is an option of, when the screen has more than one. `note`: it is only asked for, in this note.
export type StateTile = { key: string; line: string; name: string; of: string; pic: string; path: string; live?: boolean; why: string; look?: StateLook; note?: string }
// The states of one screen, or of one option of a set on it, its default first. `same`: the ones that look like the default,
// which have no tile. `missing`: declared, but the recorder could not draw them.
export type StateLine = { id: string; screen: Screen; title: string; option?: OptionAt; tiles: StateTile[]; same: StateLook[] }

export const stateName = (s: StateLook) => (s.kind === 'role' ? `Seen as ${s.option}` : s.option)
function lineOf(id: string, screen: Screen, title: string, first: Omit<StateTile, 'line' | 'of'>, looks: StateLook[], option?: OptionAt): StateLine {
	const asked = option ? [] : asks.value.filter((a) => a.route === screen.route && !looks.some((l) => slug(l.option) === slug(a.state)))
	const same = looks.filter((l) => l.reason === 'same')
	const drawn = looks.filter((l) => !same.includes(l))
	const several = new Set(looks.filter((l) => l.kind === 'state').map((l) => l.key)).size > 1
	return {
		id,
		screen,
		title,
		option,
		tiles: [
			{ ...first, line: id, of: '' },
			...drawn.map((l) => ({ key: l.pic, line: id, name: stateName(l), of: several && l.kind === 'state' ? l.name : '', pic: l.pic, path: option ? addressOf(option.set, option.option, l.path) : l.path, live: l.live, why: l.why ?? '', look: l })),
			...asked.map((a) => ({ key: askKey(screen.id, a.state), line: id, name: a.state, of: '', pic: '', path: '', why: '', note: a.note })),
		],
		same,
	}
}
export const stateLines = computed<StateLine[]>(() => {
	const looks = recording.value?.map.states ?? []
	const own = groupBy(looks.filter((l) => !l.set), (l) => l.screen)
	const byOption = groupBy(looks.filter((l) => l.set), (l) => `${l.screen} ${l.set} ${l.of}`)
	const lines: StateLine[] = []
	for (const screen of model.value.areas.flatMap((a) => a.ids).map((id) => model.value.screens.get(id)!)) {
		lines.push(lineOf(screen.id, screen, screen.name, { key: `st:${screen.id}`, name: 'Default', pic: screen.id, path: screen.path, live: true, why: screen.problem ?? '' }, own.get(screen.id) ?? []))
		for (const group of byOption.values()) {
			if (group[0].screen !== screen.id) continue
			const set = findSet(group[0].set!)
			const option = set?.options.find((o) => o.value === group[0].of || slug(o.label) === slug(group[0].of ?? ''))
			if (!set || !option) continue
			const first = { key: `st:${option.pic}`, name: 'Default', pic: option.pic, path: option.path, live: option.live, why: option.why ?? '' }
			lines.push(lineOf(`${set.id} ${option.value}`, screen, `${set.name} · ${option.label}`, first, group, { set, option }))
		}
	}
	return lines
})
export const linesOf = (screen: string) => stateLines.value.filter((l) => l.screen.id === screen)
// Something to look at beside the default.
export const hasStates = (l: StateLine) => l.tiles.length > 1
const stateTiles = computed(() => new Map(stateLines.value.flatMap((l) => l.tiles.map((t) => [t.key, { line: l, tile: t }] as const))))
export const stateAt = (key: string | null) => stateTiles.value.get(key ?? '')

// The screens that have states, by area. `count`: how many looks the screen has, its default with them.
export type StateScreen = { screen: Screen; lines: StateLine[]; count: number; names: string[]; same: string[] }
export const stateAreas = computed(() =>
	model.value.areas
		.map((a) => ({ name: a.name, screens: a.ids.map((id) => stateScreenOf(id)!).filter((s) => s.lines.some(hasStates)) }))
		.filter((a) => a.screens.length),
)
export function stateScreenOf(id: string): StateScreen | null {
	const screen = model.value.screens.get(id)
	if (!screen) return null
	const lines = linesOf(id)
	const shown = lines.filter((l) => hasStates(l) || !l.option)
	return {
		screen,
		lines: shown,
		count: 1 + lines.reduce((n, l) => n + l.tiles.filter((t) => t.look).length, 0),
		names: lines.flatMap((l) => l.tiles.filter((t) => t.look).map((t) => t.name)),
		same: lines.flatMap((l) => l.same.map(stateName)),
	}
}
const n = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`
const listed = (names: string[]) => (names.length < 2 ? names.join() : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`)
const sameText = (s: StateScreen) => {
	const same = [...new Set(s.same)]
	return same.length ? `${listed(same)} ${same.length === 1 ? 'looks' : 'look'} the same as the default.` : ''
}
// "3 states: Default, Empty and Offline. Slow looks the same as the default."
export const statesText = (s: StateScreen) => `${n(s.count, 'state', 'states')}: ${listed(['Default', ...s.names])}. ${sameText(s)}`.trim()
// The same over the tiles themselves, which have their names: "3 states. Slow looks the same as the default."
export const statesCount = (s: StateScreen) => (sameText(s) ? `${n(s.count, 'state', 'states')}. ${sameText(s)}` : n(s.count, 'state', 'states'))
export const optionsText = (set: OptionSet) => n(set.options.length, 'option', 'options')
