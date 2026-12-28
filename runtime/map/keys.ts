// The keys of the canvas. They work wherever the focus is, but for a field, an open menu, and a button that has the same key.
import { nextTick, onBeforeUnmount, onMounted } from 'vue'
import { zoomOfKey } from '../shared/zoom'
import { fitAll, layout, leaveArea, nextTile, showTile, view, zoomFull, zoomStep, zoomToTile } from './camera'
import { hold } from './gestures'
import { enlarge, openPeek, peek } from './peek'
import { pickSet, pickStates, selectTile, setPanel, state, type Tool } from './store'
import { box, close, leaveOn, pickTool } from './talk'

const TILE = '[data-tile-id]'
export const tileEl = (key: string) => document.querySelector<HTMLElement>(`[data-tile-id="${CSS.escape(key)}"]`)
// The page on a tile, without the words beside it.
export const pageOf = (key: string) => tileEl(key)?.querySelector<HTMLElement>('[data-page]')
// The tile a key is about: the one with the focus, or else the selected one.
const tileOf = (el: Element | null) => (el?.matches(TILE) ? (el as HTMLElement).dataset.tileId! : state.selected)
const menuOpen = () => !!document.querySelector('[role=menu], [role=listbox], [role=dialog][data-state=open]')
const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }

// One thing for each press, from what is on top to what is under it.
function escape(el: HTMLElement | null, typing: boolean) {
	if (box.value) close()
	else if (state.panelOpen && !state.talk && state.query[state.view]) state.query[state.view] = ''
	else if (typing) el!.blur()
	else if (state.picking) state.picking = false
	else if (state.second) state.second = null
	else if (state.tool !== 'select') pickTool('select')
	else if (state.selected) selectTile(null)
	else if (view.inArea) leaveArea()
	// Up from one set, or one screen's states, to all of them.
	else if (state.view === 'variants') pickSet('')
	else if (state.view === 'states') pickStates('')
}
function step(from: string | null, way: [number, number]) {
	const to = nextTile(from, ...way)
	if (!to) return
	selectTile(to)
	showTile(to)
	nextTick(() => tileEl(to)?.focus({ preventScroll: true }))
}
function search() {
	setPanel(true)
	nextTick(() => document.querySelector<HTMLElement>('[data-search] input, input[data-search]')?.focus())
}

export function useKeys(openMenu: (key: string) => void) {
	let spaceAt = 0
	function onKeydown(e: KeyboardEvent) {
		if (peek.value || state.compare || menuOpen()) return
		const el = e.target instanceof HTMLElement ? e.target : null
		const typing = !!el?.matches('input, textarea, [contenteditable]')
		if (e.key === 'Escape') {
			if (!e.defaultPrevented) escape(el, typing)
			return
		}
		// Cmd or Ctrl with + and - zooms the canvas, never the whole page, even from a field.
		const to = zoomOfKey(e)
		if (to && (e.metaKey || e.ctrlKey)) {
			e.preventDefault()
			return zoomStep(to === 'in' ? 1.3 : 1 / 1.3)
		}
		// With a comment or a note open, keys are for its words, wherever the focus went.
		if (typing || box.value || e.metaKey || e.ctrlKey || e.altKey) return
		if (e.key === '/') {
			e.preventDefault()
			return search()
		}
		if (!layout.value?.tiles.size) return
		const tool = { v: 'select', c: 'comment', n: 'note' }[e.key.toLowerCase()] as Tool | undefined
		if (tool && !e.repeat) {
			e.preventDefault()
			return pickTool(tool)
		}
		if (to || e.key === '0') {
			e.preventDefault()
			if (to === 'in' || to === 'out') zoomStep(to === 'in' ? 1.3 : 1 / 1.3)
			else if (to === 'selection') state.selected && zoomToTile(state.selected)
			else if (to === '1') zoomFull()
			else fitAll()
			return
		}
		// A button, a link and a row of the panel have an Enter, a Space and arrows of their own.
		if (el?.closest('button, a, [role=button], [role=toolbar]') && !el.closest(TILE)) return
		const key = tileOf(el)
		if (e.key === ' ') {
			// Held, a drag pans. A quick tap enlarges the tile.
			e.preventDefault()
			if (e.repeat) return
			Object.assign(hold, { space: true, used: false })
			spaceAt = performance.now()
		} else if (ARROWS[e.key]) {
			e.preventDefault()
			step(key, ARROWS[e.key])
		} else if (key && e.key === 'Enter') {
			e.preventDefault()
			if (state.tool === 'select') enlarge(key)
			else leaveOn(state.tool, key)
		} else if (key && (e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey))) {
			e.preventDefault()
			openMenu(key)
		}
	}
	function onKeyup(e: KeyboardEvent) {
		if (e.key !== ' ' || !hold.space) return
		hold.space = false
		if (!hold.used && performance.now() - spaceAt < 400) openPeek(tileOf(document.activeElement))
	}
	const onBlur = () => (hold.space = false)
	onMounted(() => {
		window.addEventListener('keydown', onKeydown)
		window.addEventListener('keyup', onKeyup)
		window.addEventListener('blur', onBlur)
	})
	onBeforeUnmount(() => {
		window.removeEventListener('keydown', onKeydown)
		window.removeEventListener('keyup', onKeyup)
		window.removeEventListener('blur', onBlur)
	})
}
