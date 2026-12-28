// What the map is showing: the recording as the canvas and the panel read it, the view, and what is picked and selected.
import { computed, reactive, watch } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { savedLink, type Place, type View } from './link'
import { defaultOf, hasStates, isUnused, model, optionAt, pending, sets, stateAreas, stateAt, stateLines, stateScreenOf, type MapFlow } from './model'
import { recording } from './recording'

export type Tool = 'select' | 'comment' | 'note'
// What the panel lists beside the views (TalkPanel.vue).
export type Talk = '' | 'comments' | 'notes' | 'tweaks'

export const saved = savedLink()
const pickOf = (view: View) => (saved.view === view ? saved.pick : '')

// The section of the panel with the sets no page has: folded until it is asked for.
export const UNUSED = 'unused'
export const state = reactive({
	view: saved.view as View,
	// On a phone the panel is a sheet that always starts closed; `panelPref` is how it was left on a computer.
	panelOpen: false,
	panelPref: saved.panel,
	query: { screens: '', flows: '', variants: '', states: '' } as Record<View, string>,
	collapsed: { [UNUSED]: true } as Record<string, boolean>,
	flowId: pickOf('flows'),
	// The set of variants, and the screen whose states, are open on their own. '' for all of them.
	setId: pickOf('variants'),
	stateScreen: pickOf('states'),
	tool: 'select' as Tool,
	talk: '' as Talk,
	// The screen the person is looking at, whatever the view: the map opens on it.
	screen: '',
	selected: null as string | null,
	// A second option of the same set, to look at beside the first one (compare.ts).
	second: null as string | null,
	// The other one is still to be picked, and the two that are side by side now.
	picking: false,
	compare: null as { a: string; b: string } | null,
	hovered: null as string | null,
	// The tile the keyboard is on.
	focused: null as string | null,
})

export { model }
export type { MapFlow, View }
export const screenPic = (id: string) => id
export const stepPic = (flow: string, i: number) => `flow:${flow}:${i}`

// A pick that no longer exists falls back to the first flow, and to all the sets or all the screens.
export const pickedFlow = computed<MapFlow | undefined>(() => model.value.flows.find((f) => f.id === state.flowId) ?? model.value.flows[0])
export const pickedSet = computed(() => sets.value.find((s) => s.id === state.setId))
export const pickedStates = computed(() => (state.stateScreen ? stateScreenOf(state.stateScreen) : null))
// What the link says is picked in the view that is open.
export const picked = computed(() => ({ screens: '', flows: pickedFlow.value?.id ?? '', variants: pickedSet.value?.id ?? '', states: pickedStates.value?.screen.id ?? '' })[state.view])

// ---- The window
export const { width } = useWindowSize()
export const narrow = computed(() => width.value < 768)
export const sheetOpen = computed(() => narrow.value && state.panelOpen)
watch(narrow, (n) => (state.panelOpen = n ? false : state.panelPref), { immediate: true })
export function setPanel(open: boolean) {
	state.panelOpen = open
	if (!narrow.value) state.panelPref = open
}

// The rail and its panel are one card that floats CARD_INSET from the window's edge, with a 1px outline on each side.
export const RAIL_W = 50
export const PANEL_W = 240
export const CARD_INSET = 4
// What the canvas keeps clear on the left.
export const inset = computed(() => (narrow.value ? RAIL_W : CARD_INSET + 2 + RAIL_W + (state.panelOpen ? PANEL_W : 0)))
// Centred on the free canvas, and gliding with the panel as it opens and closes.
export const centred = computed(() => ({ left: '50%', transform: `translateX(calc(-50% + ${inset.value / 2}px))`, transition: 'transform 180ms ease-out' }))

// ---- What the panel lists
const matches = (text: string, query: string) => text.toLowerCase().includes(query)
const queryOf = (view: View) => state.query[view].trim().toLowerCase()
export const flowRows = computed(() => {
	const q = queryOf('flows')
	return model.value.flows.filter((f) => matches(f.name, q) || f.steps.some((s) => matches(s.name, q)))
})
export const areaRows = computed(() => {
	const q = queryOf('screens')
	return model.value.areas
		.map((a) => ({ name: a.name, screens: a.ids.map((id) => model.value.screens.get(id)!).filter((s) => matches(s.name, q) || matches(a.name, q)) }))
		.filter((a) => a.screens.length)
})

// What the overview and the panel show of Variants and States: all of them, or what the search finds. When it finds nothing
// the panel says so, and the canvas stays as it was.
export const setRows = computed(() => {
	const q = queryOf('variants')
	return sets.value.filter((s) => matches(s.name, q) || matches(s.where, q) || s.options.some((o) => matches(o.label, q)))
})
export const usedSets = computed(() => sets.value.filter((s) => !isUnused(s)))
export const shownSets = computed(() => {
	const found = setRows.value.filter((s) => !isUnused(s))
	// With nothing else to show, the ones no page has.
	return [found, state.query.variants.trim() ? setRows.value : [], usedSets.value].find((all) => all.length) ?? sets.value
})
export const stateRows = computed(() => {
	const q = queryOf('states')
	return stateAreas.value
		.map((a) => ({ name: a.name, screens: a.screens.filter((s) => matches(s.screen.name, q) || matches(a.name, q) || [...s.names, ...s.lines.map((l) => l.title)].some((n) => matches(n, q))) }))
		.filter((a) => a.screens.length)
})
export const shownStates = computed(() => (stateRows.value.length ? stateRows.value : stateAreas.value))

// The screens a screen leads to, each once.
export function leadsTo(id: string) {
	const { screens, links } = model.value
	return [...new Set(links.filter((l) => l[0] === id).map((l) => l[1]))].filter((x) => x !== id && screens.has(x))
}

// ---- Selecting
export function selectTile(key: string | null) {
	state.selected = key
	state.second = null
	state.picking = false
	// Nothing is the current screen once the person lets go of it on the map.
	if (!key && state.view === 'screens') state.screen = ''
}
export function setView(view: View) {
	state.talk = ''
	switchTo(view)
}
function switchTo(view: View) {
	if (state.view === view) return
	state.view = view
	state.selected = view === 'screens' && model.value.screens.has(state.screen) ? state.screen : null
	state.second = state.hovered = state.focused = null
	state.picking = false
}
// A rail button: the selected one brings back a collapsed panel and leaves the canvas as it is, another one switches to its
// view too. With the panel open, the button of Variants or of States goes up to all of them.
export function openView(view: View) {
	const wasOpen = state.panelOpen
	setPanel(true)
	if (wasOpen && state.view === view && !state.talk) {
		if (view === 'variants') pickSet('')
		if (view === 'states') pickStates('')
	}
	setView(view)
}
// What is picked in the panel is on the canvas, so the phone's sheet closes over it.
export const leaveSheet = () => sheetOpen.value && setPanel(false)
export function pickFlow(id: string) {
	leaveSheet()
	const same = pickedFlow.value?.id === id
	state.flowId = id
	if (!same) selectTile(null)
}
// Going up to the overview keeps the tile that was selected, as it is there too.
function pickIn(pick: 'setId' | 'stateScreen', id: string) {
	leaveSheet()
	if (state[pick] === id) return
	state[pick] = id
	if (id) selectTile(null)
}
export const pickSet = (id: string) => pickIn('setId', id)
export const pickStates = (id: string) => pickIn('stateScreen', id)
// One option in its set, or the states of one screen, from anywhere on the canvas.
export function openSet(id: string, key: string | null = null) {
	setView('variants')
	pickSet(id)
	selectTile(key)
}
export function openStates(screen: string, key: string | null = null) {
	setView('states')
	pickStates(screen)
	selectTile(key)
}

// A tile knows its place on the canvas by its key: a screen's id on the map, `step-3` in a flow, `var:lead-card:compact` for an
// option and `st:leads:data:empty` for a state.
export type TileInfo = { screen: string; name: string; where: string; path: string; pic: string; problem: string }
export function tileInfo(key: string | null, view = state.view): TileInfo | null {
	if (!key) return null
	if (view === 'flows') {
		const flow = pickedFlow.value
		const i = Number(key.slice('step-'.length))
		const step = flow?.steps[i]
		return flow && step ? { screen: step.screen, name: step.name, where: `${flow.name} › ${step.name}`, path: step.path, pic: stepPic(flow.id, i), problem: step.problem ?? '' } : null
	}
	if (view === 'variants') {
		const at = optionAt(key)
		return at ? { screen: at.set.screen, name: at.option.label, where: `${at.set.name} › ${at.option.label}`, path: at.option.path, pic: at.option.pic, problem: at.option.why ?? '' } : null
	}
	if (view === 'states') {
		const at = stateAt(key)
		return at ? { screen: at.line.screen.id, name: at.tile.name, where: `${at.line.title} › ${at.tile.name}`, path: at.tile.path, pic: at.tile.pic, problem: at.tile.why } : null
	}
	const s = model.value.screens.get(key)
	return s ? { screen: s.id, name: s.name, where: s.name, path: s.path, pic: screenPic(s.id), problem: s.problem ?? '' } : null
}

// A newer recording. The flow on show stays the one on show, and a selected step is found by its name: its place may be
// another step's now. One that is gone is let go of.
watch(
	model,
	(now, was) => {
		if (!was.flows.length) return
		const before = was.flows.find((f) => f.id === state.flowId) ?? was.flows[0]
		state.flowId = before.id
		if (state.view !== 'flows' || !state.selected) return
		const name = before.steps[Number(state.selected.slice('step-'.length))]?.name
		const steps = now.flows.find((f) => f.id === before.id)?.steps ?? []
		const same = steps[Number(state.selected.slice('step-'.length))]?.name === name
		const i = steps.findIndex((s) => s.name === name)
		if (!same) selectTile(i < 0 ? null : `step-${i}`)
	},
	{ flush: 'sync' },
)

// ---- Leaving
// The prototype's page for what the person is looking at: the selected tile, on its option or state, else the screen that is
// open or was looked at last, else the page they came from.
export const backPath = computed(() => {
	const open = state.view === 'variants' ? pickedSet.value?.screen : state.view === 'states' ? pickedStates.value?.screen.id : ''
	return tileInfo(state.selected)?.path ?? model.value.screens.get(open || state.screen)?.path ?? saved.path
})

// ---- Arriving
// The tile the link names, or the screen of the prototype's page the person came from. A page can be at another address
// than its screen's picture was taken at (`/tickets/7` for `/tickets/:id`), so the route is tried too.
const parts = (path: string) => path.split(/[?#]/)[0].split('/').filter(Boolean)
const onRoute = (path: string, route: string) => {
	const [is, may] = [parts(path), parts(route)]
	return is.length === may.length && may.every((part, i) => part.startsWith(':') || part === is[i])
}
const screenAt = (full: string) => {
	const path = full.split('?')[0]
	const all = [...model.value.screens.values()]
	return all.find((s) => s.path === path) ?? all.find((s) => s.route === path) ?? all.find((s) => onRoute(path, s.route))
}
export function arrivedAt(shows: (key: string) => boolean): { key: string | null; linked: boolean } {
	// A step is named by its place in the flow, which says nothing in another flow.
	const gone = state.view === 'flows' && saved.pick && !model.value.flows.some((f) => f.id === saved.pick)
	if (saved.at && !gone && shows(saved.at)) return { key: saved.at, linked: true }
	if (!saved.path || state.view !== 'screens') return { key: null, linked: false }
	return { key: screenAt(saved.path)?.id ?? null, linked: false }
}

// A link of the first canvas, and the ways in from the prototype (runtime/shell/DemoPill.vue), name what they open as that
// canvas did: a set of a page, one option of it (its states), a page (its states), or `auto`, the first thing there is
// on the page, or else in the prototype. A set that is gone is looked for among all of them. Null when the recording has nothing of it.
export function placeOf(canvas: string, path: string): Omit<Place, 'panel'> | null {
	const [kind, rest = ''] = [canvas.split(':')[0], canvas.slice(canvas.indexOf(':') + 1)]
	const screen = screenAt(kind === 'page' ? rest : path)
	if (kind === 'set' || kind === 'opt') {
		const [page, key, ...named] = rest.split('/')
		const value = named.join('/')
		const found = sets.value.filter((s) => s.key === key)
		const set = found.find((s) => s.page.toLowerCase().replace(/[^a-z0-9]+/g, '-').includes(page)) ?? found[0]
		if (!set) return pending.value || !sets.value.length ? null : { view: 'variants', pick: '', at: null }
		const option = kind === 'opt' && set.options.find((o) => o.value === value)
		if (!option) return { view: 'variants', pick: set.id, at: kind === 'set' ? null : defaultOf(set).pic }
		const line = stateLines.value.find((l) => l.option?.option === option)
		return line ? { view: 'states', pick: line.screen.id, at: line.tiles[0].key } : { view: 'variants', pick: set.id, at: option.pic }
	}
	const set = kind === 'auto' && screen && sets.value.find((s) => s.screen === screen.id)
	if (set) return { view: 'variants', pick: set.id, at: null }
	if (screen && stateLines.value.some((l) => l.screen === screen && hasStates(l))) return { view: 'states', pick: screen.id, at: null }
	return kind === 'auto' && !pending.value && (sets.value.length || stateAreas.value.length) ? { view: sets.value.length ? 'variants' : 'states', pick: '', at: null } : null
}
// `keepTalk`: a list of the panel led here, and stays.
export function goTo({ view, pick, at }: Omit<Place, 'panel'>, keepTalk = false) {
	if (keepTalk) switchTo(view)
	else setView(view)
	if (view === 'flows') pickFlow(pick)
	if (view === 'variants') pickSet(pick)
	if (view === 'states') pickStates(pick)
	selectTile(at)
}
// Its options may still be on their way: it is tried again with each recording until they are all there.
watch(
	recording,
	(now) => {
		if (!now || !saved.canvas) return
		const place = placeOf(saved.canvas, saved.path)
		if (!place && pending.value) return
		saved.canvas = ''
		if (place) goTo(place)
	},
	{ immediate: true, flush: 'sync' },
)

// The screen of the selected tile, in any view, is the current one.
watch(
	() => state.selected,
	(key) => (state.screen = tileInfo(key)?.screen || state.screen),
	{ flush: 'sync' },
)
