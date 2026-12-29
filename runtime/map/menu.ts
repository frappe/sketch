// What can be done with a tile, and with the empty canvas: one list, whether it opens from the three dots, a right click, a
// long press or the keyboard (TileDots.vue, CanvasMenu.vue). Only what applies to the tile, and what this person may do, is
// in it.
import { h } from 'vue'
import { KeyboardShortcut, toast, type DropdownOptions } from 'frappe-ui'
import { askFor, askForStates, askableOn, askedStates, undoAsk } from './ask'
import { canNote, prototypeUrl } from './boot'
import { fitAll, pickScreen, zoomStep, zoomTo, zoomToTile } from './camera'
import { compareFrom } from './compare'
import { linkTo } from './link'
import { defaultOf, hasStates, optionAt, sets, stateAt, stateLines } from './model'
import { askDelete, askKeep } from './deleting'
import { canDelete, canKeep, canMakeDefault, setDefault } from './options'
import { openPeek, peekItems } from './peek'
import { openSet, openStates, picked, pickSet, pickStates, setView, state, tileInfo } from './store'

type Item = { label: string; icon: string; onClick?: () => void; submenu?: Item[]; disabled?: boolean; slots?: { suffix: () => unknown } }
const item = (label: string, icon: string, onClick: () => void, combo?: string): Item => ({
	label,
	icon,
	// Once the menu is gone and has given the focus back, so what opens now keeps it.
	onClick: () => void setTimeout(onClick),
	...(combo ? { slots: { suffix: () => h(KeyboardShortcut, { combo }) } } : {}),
})
// Groups with a line between them, and no words over them.
const grouped = (groups: (Item | false)[][]) =>
	groups
		.map((g) => g.filter((x): x is Item => !!x))
		.filter((g) => g.length)
		.map((options, i) => ({ key: `g${i}`, group: `g${i}`, hideLabel: true, options })) as DropdownOptions

export function openPrototype(key: string | null) {
	location.assign(prototypeUrl(tileInfo(key)?.path))
}
async function copyLink(key: string) {
	try {
		await navigator.clipboard.writeText(linkTo({ view: state.view, pick: picked.value, at: key, panel: true }))
		toast.success('Link copied')
	} catch {
		toast.error('Could not copy the link')
	}
}

// ---- What each kind of tile has of its own
function optionItems(key: string): (Item | false)[][] {
	const { set, option } = optionAt(key)!
	const line = stateLines.value.find((l) => l.option?.option.pic === option.pic && hasStates(l))
	const asked = askedStates(key)
	return [
		[
			set.options.length > 1 && item('Compare with…', 'lucide-columns-2', () => compareFrom(key)),
			canMakeDefault(key) && item('Make default', 'lucide-star', () => setDefault(key)),
			canKeep(key) && item('Keep only this', 'lucide-check', () => askKeep(key)),
			canDelete(key) && item('Delete variant', 'lucide-trash-2', () => askDelete(key)),
		],
		// With no states yet they can be asked for, as on the screens.
		[
			line
				? item('States', 'lucide-layers', () => openStates(line.screen.id, line.tiles[0].key))
				: canNote && (asked ? item('Undo asking for states', 'lucide-undo-2', () => undoAsk(asked)) : item('Ask for its states', 'lucide-layers', () => askForStates(key))),
		],
	]
}
function screenItems(key: string): (Item | false)[][] {
	const id = tileInfo(key)!.screen
	const own = sets.value.filter((s) => s.screen === id)
	const left = state.view === 'screens' ? askableOn(id) : []
	return [
		[
			stateLines.value.some((l) => l.screen.id === id && hasStates(l)) && item('See its states', 'lucide-layers', () => openStates(id)),
			own.length > 0 &&
				item('See its variants', 'lucide-columns-2', () => {
					// One set opens on its own; with more of them the overview opens where they start.
					if (own.length === 1) return openSet(own[0].id)
					setView('variants')
					pickSet('')
					state.selected = defaultOf(own[0]).pic
				}),
			state.view === 'flows' && item('Show in Screens', 'lucide-layout-grid', () => pickScreen(id)),
		],
		[left.length > 0 && { label: 'Ask for a state', icon: 'lucide-plus', submenu: left.map((name) => ({ label: name, icon: '', onClick: () => askFor(id, name) })) }],
	]
}

export function tileItems(key: string): DropdownOptions {
	const info = tileInfo(key)
	if (!info) return []
	const asked = state.view === 'states' ? stateAt(key)?.tile.note : undefined
	if (asked) return grouped([[item('Undo', 'lucide-undo-2', () => undoAsk(asked))]])
	const own = { screens: screenItems, flows: screenItems, variants: optionItems, states: () => (state.stateScreen ? [] : [[item('Open its states', 'lucide-layers', () => pickStates(info.screen))]]) }[state.view]
	return grouped([
		[peekItems.value.some((i) => i.key === key) && item('Enlarge', 'lucide-maximize-2', () => openPeek(key), 'Space'), item('Open', 'lucide-arrow-up-right', () => openPrototype(key))],
		...own(key),
		[item('Copy link', 'lucide-link', () => copyLink(key))],
	])
}
// Under the percentage, in the corner.
export const zoomItems = () =>
	grouped([
		[
			item('Zoom in', '', () => zoomStep(1.3), '+'),
			item('Zoom out', '', () => zoomStep(1 / 1.3), '-'),
			item('Fit all', '', fitAll, '0'),
			{ ...item('Zoom to selection', '', () => zoomToTile(state.selected!), 'Shift+2'), disabled: !state.selected },
		],
		[item('50%', '', () => zoomTo(0.5)), item('100%', '', () => zoomTo(1), 'Shift+0'), item('200%', '', () => zoomTo(2))],
	])
export const canvasItems = () => [item('Fit all', 'lucide-maximize', fitAll, '0')] as DropdownOptions
