// Delete variant and Keep only this: who may do each to an option, and the one option the confirm dialog
// (ConfirmVariantDialog.vue) is asking about. The menu's items and Delete on the keyboard only ask; the dialog's red
// button is the click that writes (actions.ts deleteVariant, keepOnly).
import { shallowRef } from 'vue'
import { useEventListener } from '@vueuse/core'
import { typing } from '../shared/dom'
import { isClosed, spotOfThread, threads } from '../shell/comments'
import { canDelete, isOwner } from './actions'
import { optionAt, originOf, type OptionAt } from './model'
import { state } from './store'

// While the set has another option, and no tool is in hand.
const choosable = ({ set, option }: OptionAt) => !!option.value && set.options.length > 1 && state.tool === 'select'

// The owner's, on an option of a set of theirs (it names its file and set).
export const mayKeep = (at: OptionAt) => choosable(at) && isOwner() && !!at.set.file && !!at.set.name

// The owner may delete any option: a slot of their own tag, as for Keep only this, or a variant a person added. An
// invited editor, only a variant they added.
export const mayDelete = (at: OptionAt) => choosable(at) && (at.option.author ? canDelete(at.option.value, at.option.author) : mayKeep(at))

// Open threads on one option, by the option's label.
export type Commented = { label: string; n: number }
// `comments` holds the options with open threads that would be marked resolved, in canvas order: the option for a
// delete, every other option for a keep. `others` is how many options a keep removes.
// `branches` is how many options the canvas draws as the deleted one's branches: they stay, and move up a level.
type Asked = { at: OptionAt; comments: Commented[] }
export type Asking = (Asked & { kind: 'delete'; branches: number }) | (Asked & { kind: 'keep'; others: number })
export const asking = shallowRef<Asking | null>(null)

// The set's options that pass `which` and have open threads, in the order the canvas shows them: they count as
// resolved once the option has gone (comments.ts isGone). An option the canvas does not show comes last.
function openThreads({ set }: OptionAt, which: (option: string) => boolean): Commented[] {
	const by = new Map<string, Commented>()
	for (const th of threads.value) {
		const s = spotOfThread(th)
		if (!s || isClosed(th) || s.tile.kind !== 'set' || s.tile.groupKey !== set.key || !which(s.tile.option)) continue
		const at = by.get(s.tile.option) ?? { label: s.tile.optionLabel || s.tile.option, n: 0 }
		at.n++
		by.set(s.tile.option, at)
	}
	const rank = (option: string) => {
		const i = set.options.findIndex((o) => o.value === option)
		return i < 0 ? set.options.length : i
	}
	return [...by.entries()]
		.sort(([a], [b]) => rank(a) - rank(b))
		.map(([option, c]) => ({ ...c, label: set.options.find((o) => o.value === option)?.label || c.label }))
}

// The option `key` while the canvas shows it and nothing is being asked yet.
const askable = (key: string) => (asking.value ? undefined : optionAt(key))

// Ask about deleting the option `key`. Nothing happens when the canvas no longer shows it or this person may not.
export function askDelete(key: string): boolean {
	const at = askable(key)
	if (!at || !mayDelete(at)) return false
	const { options } = at.set
	asking.value = { at, kind: 'delete', branches: options.filter((o) => originOf(options, o) === at.option).length, comments: openThreads(at, (o) => o === at.option.value) }
	return true
}

// Ask about keeping only the option `key`.
export function askKeep(key: string): boolean {
	const at = askable(key)
	if (!at || !mayKeep(at)) return false
	asking.value = { at, kind: 'keep', others: at.set.options.length - 1, comments: openThreads(at, (o) => o !== at.option.value) }
	return true
}

// Something is open over the canvas: a menu, a dialog, a popover, the comment box.
const layerOpen = () => !!document.querySelector('[role="dialog"], [role="menu"], [role="listbox"], [data-dismissable-layer], [data-comment-popover]')

// Delete (or Backspace) on the selected option asks. Never while the person types, holds a modifier, or has a menu,
// dialog or popover open. Called in a component's setup: its listener goes when the component does.
export function listenForDelete() {
	useEventListener(document, 'keydown', (e: KeyboardEvent) => {
		if (e.key !== 'Delete' && e.key !== 'Backspace') return
		const alone = state.view === 'variants' && !state.compare && !state.picking && !state.second
		if (!alone || !state.selected || e.defaultPrevented || e.repeat || e.isComposing || typing(e.target)) return
		if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return
		if (!layerOpen() && askDelete(state.selected)) e.preventDefault()
	})
}
