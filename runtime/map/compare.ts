// Picking two options of a set to look at side by side (Compare.vue). Either both are selected first (Shift, Cmd or Ctrl with
// a click), or Compare on one of them waits for a click on the other. The one that was picked first stands on the left.
import { computed } from 'vue'
import { optionAt } from './model'
import { selectTile, state } from './store'

const setOf = (key: string | null) => (state.view === 'variants' ? optionAt(key)?.set : undefined)
// The set the other option is being picked from, while it is: the rest of the canvas steps back.
export const pickedFrom = computed(() => (state.picking ? (setOf(state.selected)?.id ?? '') : ''))

export function openCompare(a: string, b: string) {
	state.second = null
	state.picking = false
	state.compare = { a, b }
}
export function compareFrom(key: string) {
	selectTile(key)
	const others = setOf(key)?.options.filter((o) => o.pic !== key) ?? []
	// With only one other there is nothing to pick.
	if (others.length === 1) openCompare(key, others[0].pic)
	else state.picking = others.length > 1
}
// A click on the canvas, on a tile or beside them. Says whether it was about comparing; if not, it is a plain click.
export function clickToCompare(key: string | null, add: boolean): boolean {
	const same = !!key && !!setOf(key) && setOf(key) === setOf(state.selected)
	if (state.picking) {
		if (!key) state.picking = false
		else if (same && key !== state.selected) openCompare(state.selected!, key)
		return true
	}
	if (!add || !same) return false
	if (key === state.second) state.second = null
	else if (key === state.selected && state.second) selectTile(state.second)
	else if (key !== state.selected) state.second = key
	return true
}
