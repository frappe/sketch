// What the person has just done to a set of variants, before the recording knows of it: another default, or options that
// are gone. The set is shown as it is now, and the recording's own takes over once one is made of the prototype since.
import { reactive, watch } from 'vue'
import type { OptionSet } from '../record/types'
import { recording, refresh, waitWhile } from './recording'

const edited = reactive(new Map<string, { set: OptionSet; stamp: string }>())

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
