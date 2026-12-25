// What the map is showing: the recording as the canvas and the panel read it, the view, and what is picked and selected.
import { computed, reactive, ref, watch } from 'vue'
import { useWindowSize } from '@vueuse/core'
import type { Screen } from '../record/types'
import { shapeOf } from './shape'
import { recording } from './recording'
import { savedLink } from './link'
import { readingOrder } from './sitemap'

export type View = 'screens' | 'flows'

const saved = savedLink()

export const state = reactive({
	view: saved.view as View,
	// On a phone the panel is a sheet that always starts closed; `panelPref` is how it was left on a computer.
	panelOpen: false,
	panelPref: saved.panel,
	query: { screens: '', flows: '' } as Record<View, string>,
	collapsed: {} as Record<string, boolean>,
	flowId: saved.pick,
	// The screen the person is looking at, whatever the view: the map opens on it.
	screen: '',
	selected: null as string | null,
	hovered: null as string | null,
	// The tile the keyboard is on.
	focused: null as string | null,
})

// ---- The recording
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
export const screenPic = (id: string) => id
export const stepPic = (flow: string, i: number) => `flow:${flow}:${i}`

// A pick that no longer exists falls back to the first flow.
export const pickedFlow = computed<MapFlow | undefined>(() => model.value.flows.find((f) => f.id === state.flowId) ?? model.value.flows[0])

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

// Where a screen leads, what leads to it, and the flows with a step on it, each once and in the recording's order.
export function connectionsOf(id: string) {
	const { screens, links, flows } = model.value
	const names = (ids: string[]) => [...new Set(ids)].filter((x) => x !== id && screens.has(x)).map((x) => screens.get(x)!)
	return {
		leadsTo: names(links.filter((l) => l[0] === id).map((l) => l[1])),
		reachedFrom: names(links.filter((l) => l[1] === id).map((l) => l[0])),
		flows: flows.filter((f) => f.steps.some((s) => s.screen === id)),
	}
}

// ---- Selecting
export function selectTile(key: string | null) {
	state.selected = key
	// Nothing is the current screen once the person lets go of it on the map.
	if (!key && state.view === 'screens') state.screen = ''
}
export function setView(view: View) {
	if (state.view === view) return
	state.view = view
	state.selected = view === 'screens' && model.value.screens.has(state.screen) ? state.screen : null
	state.hovered = state.focused = null
}
// A rail button: the selected one brings back a collapsed panel, another one switches to its view too.
export function openView(view: View) {
	setPanel(true)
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

// A tile knows its place on the canvas by its key: a screen's id on the map, `step-3` in a flow.
export type TileInfo = { screen: string; name: string; where: string; path: string; pic: string; problem: string }
export function tileInfo(key: string | null): TileInfo | null {
	if (!key) return null
	if (state.view === 'flows') {
		const flow = pickedFlow.value
		const i = Number(key.slice('step-'.length))
		const step = flow?.steps[i]
		return flow && step ? { screen: step.screen, name: step.name, where: `${flow.name} › ${step.name}`, path: step.path, pic: stepPic(flow.id, i), problem: step.problem ?? '' } : null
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

// ---- Arriving
// The tile the link names, or the screen of the prototype's page the person came from. A page can be at another address
// than its screen's picture was taken at (`/tickets/7` for `/tickets/:id`), so the route is tried too.
const parts = (path: string) => path.split(/[?#]/)[0].split('/').filter(Boolean)
const onRoute = (path: string, route: string) => {
	const [is, may] = [parts(path), parts(route)]
	return is.length === may.length && may.every((part, i) => part.startsWith(':') || part === is[i])
}
export function arrivedAt(shows: (key: string) => boolean): { key: string | null; linked: boolean } {
	// A step is named by its place in the flow, which says nothing in another flow.
	const gone = state.view === 'flows' && saved.pick && !model.value.flows.some((f) => f.id === saved.pick)
	if (saved.at && !gone && shows(saved.at)) return { key: saved.at, linked: true }
	if (!saved.path || state.view !== 'screens') return { key: null, linked: false }
	const all = [...model.value.screens.values()]
	const hit = all.find((s) => s.path === saved.path) ?? all.find((s) => s.route === saved.path) ?? all.find((s) => onRoute(saved.path, s.route))
	return { key: hit?.id ?? null, linked: false }
}

// The screen of the selected tile, in either view, is the current one.
watch(
	() => state.selected,
	(key) => (state.screen = tileInfo(key)?.screen || state.screen),
	{ flush: 'sync' },
)
