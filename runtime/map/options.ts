// What can be done with an option of a set: Make default, Keep only this and Delete variant, each with Undo (actions.ts,
// deleting.ts). The canvas shows a change at once (edits.ts).
import { toast } from 'frappe-ui'
import type { OptionSet } from '../record/types'
import { busyTile, isOwner, makeDefault, makeFailure, onChange, settled, type Change } from './actions'
import { askDelete, askKeep, mayDelete, mayKeep } from './deleting'
import { showSet } from './edits'
import { defaultOf, optionAt, originOf, sets, type OptionAt } from './model'
import { refresh } from './recording'
import { state } from './store'

const can = (may: (at: OptionAt) => boolean) => (key: string) => {
	const at = optionAt(key)
	return !!at && may(at)
}
export const canMakeDefault = can(({ set, option }) => isOwner() && !!set.file && set.options.length > 1 && defaultOf(set) !== option)
export const canKeep = can(mayKeep)
export const canDelete = can(mayDelete)
export const busy = busyTile
export const keepOnlyThis = askKeep
export const deleteVariant = askDelete
export async function setDefault(key: string) {
	const at = optionAt(key)
	if (at) await makeDefault(at).catch((e: Error) => toast.error(makeFailure(e)))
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
	const set = sets.value.find((s) => s.name === c.set && s.file === c.file && s.options.some((o) => o.value === c.was))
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

export const initOptions = () => onChange(changed)
