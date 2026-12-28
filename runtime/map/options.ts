// What can be done with an option of a set: Make default, Keep only this and Delete variant, each with Undo. The words, the
// dialogs, the toasts and the calls are the viewer's own (runtime/shell/actions.ts, deleting.ts). They read the set from the
// `canvas` the shell keeps, so the recording is told to it here. The canvas shows a change at once (edits.ts).
import { computed, watch } from 'vue'
import { toast } from 'frappe-ui'
import type { OptionSet, SetOption } from '../record/types'
import { busyTile, initActions, isOwner, makeDefault, makeFailure, settled, type Change } from '../shell/actions'
import { canvas, type ShellTile } from '../shell/canvas'
import { askDelete, askKeep, mayDelete, mayKeep } from '../shell/deleting'
import { boot } from './boot'
import { showSet } from './edits'
import { defaultOf, model, optionAt, originOf, sets, type MapSet } from './model'
import { refresh } from './recording'
import { optionSpot, pagesOf } from './spots'
import { state } from './store'

const tileOf = (set: MapSet, o: SetOption): ShellTile => ({
	id: o.pic,
	spot: optionSpot(set, o),
	label: o.label,
	isDefault: o.isDefault,
	author: o.author,
	setName: set.name,
	setFile: set.file,
	setCount: set.options.length,
	branches: set.options.filter((x) => originOf(set.options, x) === o).length,
})
const tiles = computed(() => sets.value.flatMap((set) => set.options.map((o) => tileOf(set, o))))
const tileAt = (key: string) => tiles.value.find((t) => t.id === key)

export const canMakeDefault = (key: string) => {
	const at = optionAt(key)
	return isOwner() && !!at && !!at.set.file && at.set.options.length > 1 && defaultOf(at.set) !== at.option
}
export const canKeep = (key: string) => !!tileAt(key) && mayKeep(tileAt(key)!)
export const canDelete = (key: string) => !!tileAt(key) && mayDelete(tileAt(key)!)
export const busy = busyTile
export const keepOnlyThis = askKeep
export const deleteVariant = askDelete
export async function setDefault(key: string) {
	const at = optionAt(key)
	if (!at) return
	await makeDefault({ name: at.set.name, file: at.set.file }, at.option.value, key).catch((e: Error) => toast.error(makeFailure(e)))
}

// ---- After a write
const keyOf = (c: Change) => [c.did, c.file, c.set, c.was].join('\n')
const before = new Map<string, OptionSet>()
function changed(c?: Change) {
	settled()
	if (!c) return void refresh()
	if (c.undone) {
		const was = before.get(keyOf(c))
		return was ? showSet(was) : void refresh()
	}
	const set = sets.value.find((s) => s.name === c.set && s.options.some((o) => o.value === c.was))
	if (!set) return void refresh()
	before.set(keyOf(c), set)
	const { where, frame, isPart, ...plain } = set
	const options = {
		default: () => set.options.map((o) => ({ ...o, isDefault: o.value === c.was })),
		// A teammate's option that is kept is the owner's now, under the name the server gave it.
		keep: () => set.options.filter((o) => o.value === c.was).map((o) => ({ ...o, value: c.option, label: c.label, author: '', from: '', isDefault: true })),
		// What branches from it moves up a level (sketch/variant_branches.py).
		delete: () => {
			const gone = set.options.find((o) => o.value === c.was)
			return set.options.filter((o) => o !== gone).map((o) => (gone && originOf(set.options, o) === gone ? { ...o, from: gone.from } : o))
		},
	}[c.did]()
	// A selected option that has gone hands the selection to the one after it, else the one before: the keyboard goes on
	// from there.
	const at = set.options.findIndex((o) => o.pic === state.selected)
	if (at >= 0 && !options.some((o) => o.pic === state.selected)) state.selected = (options[at] ?? options[options.length - 1])?.pic ?? null
	showSet({ ...plain, options })
}

export function initOptions() {
	initActions({ name: boot.name, slug: boot.slug, role: boot.role, me: boot.me?.username ?? '', reload: changed })
	canvas.open = true
	watch([model, sets], () => Object.assign(canvas, { model: pagesOf(), tiles: tiles.value }), { immediate: true, flush: 'sync' })
	watch(() => state.tool, (tool) => (canvas.tool = tool === 'select' ? '' : tool), { immediate: true, flush: 'sync' })
	// The option Delete on the keyboard is about.
	watch(
		() => (state.view === 'variants' && !state.compare && !state.picking && !state.second ? state.selected : null),
		(key) => (canvas.live = key && optionAt(key) ? key : ''),
		{ immediate: true, flush: 'sync' },
	)
}
