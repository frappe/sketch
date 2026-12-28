// What the person has just done to a set of variants, before the recording knows of it: another default, or options that
// are gone. The set is shown as it is now, and the recording's own takes over once one is made of the prototype since.
// The tab keeps it until then, so that a reload does not show the default from before.
import { reactive, watch } from 'vue'
import type { OptionSet } from '../record/types'
import { boot } from './boot'
import { recording, refresh, waitWhile } from './recording'

type Edit = { set: OptionSet; stamp: string }
const KEPT = `sketch-canvas-edits:${boot.base}`
function kept(): [string, Edit][] {
	// A recording that is up to date holds them all, or what was put back since.
	if (boot.map.state === 'fresh') return []
	try {
		return JSON.parse(sessionStorage.getItem(KEPT) ?? '[]')
	} catch {
		return []
	}
}
const edited = reactive(new Map<string, Edit>(kept()))
watch(edited, () => {
	try {
		sessionStorage.setItem(KEPT, JSON.stringify([...edited]))
	} catch {
		// No storage: a reload shows what the recording has.
	}
})

export const editedSets = (sets: OptionSet[]): OptionSet[] => {
	const shown = sets.map((s) => edited.get(s.id)?.set ?? s)
	// One the recording was made without: its options came back with Undo.
	for (const [id, { set }] of edited) if (!sets.some((s) => s.id === id)) shown.push(set)
	return shown
}
waitWhile(() => edited.size > 0)
export const isEdited = (id: string) => edited.has(id)

export function showSet(set: OptionSet) {
	edited.set(set.id, { set, stamp: recording.value?.stamp ?? '' })
	void refresh()
}

watch(recording, (now) => {
	if (now?.fresh) for (const [id, { stamp }] of edited) if (stamp !== now.stamp) edited.delete(id)
})
