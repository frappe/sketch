// Asking the agent for a state a screen does not have: a note on the screen's tile, as the Note tool makes one. It is on the
// server before the person is told so; when it cannot be saved it is taken back, and the reason is shown.
import { nextTick } from 'vue'
import { toast } from 'frappe-ui'
import { addNote, notes, removeNote, type Note } from '../shell/annotate'
import { saveNow } from '../shell/notes'
import { tileAnchor } from '../shell/tiles'
import { askKey, askText, askable } from './asks'
import { canNote } from './boot'
import { showTile } from './camera'
import { linesOf, model, optionAt } from './model'
import { optionSpot, screenSpot } from './spots'
import { openStates, state } from './store'
import { openTalk } from './talk'

export const undoAsk = removeNote

// What is left to ask for on a screen.
export function askableOn(screen: string) {
	if (!canNote) return []
	const line = linesOf(screen).find((l) => !l.option)
	return askable([...(line?.tiles ?? []).map((t) => t.look?.option ?? t.name), ...(line?.same ?? []).map((l) => l.option)])
}
// Saved before the person is told so, and what to do once it is.
async function leaveNote(note: Omit<Note, 'id' | 'createdAt'>, show?: () => void) {
	const id = addNote(note)
	const why = await saveNow()
	if (!why) return show && void toast.success('Added to your notes for the agent', { action: { label: 'Show', onClick: show } })
	removeNote(id)
	toast.error(`Could not add the note: ${why}. Try again.`)
}
export function askFor(screen: string, name: string) {
	const s = model.value.screens.get(screen)
	const spot = screenSpot(screen)
	if (!s || !spot) return
	const key = askKey(screen, name)
	const inStates = state.view === 'states'
	if (inStates) void nextTick(() => showTile(key))
	// In States its tile says so.
	return leaveNote({ ...tileAnchor(spot, { fx: 0.5, fy: 0.5 }), note: askText(name, s.name, s.route) }, inStates ? undefined : () => openStates(screen, key))
}

// An option with no states of its own: the words are the first canvas's, so a note left there is known here too.
const OPENING = 'Build the states for'
export function askedStates(key: string) {
	const at = optionAt(key)
	return at && notes.value.find((n) => n.note.startsWith(OPENING) && n.tile?.kind === 'set' && n.tile.groupKey === at.set.key && n.tile.option === at.option.value)?.id
}
export async function askForStates(key: string) {
	const at = optionAt(key)
	if (!at) return
	const { set, option } = at
	const note = `${OPENING} ${set.name} · ${option.label}${set.file ? ` (${set.file})` : ''}. Follow the States section of the Sketch skill.`
	await leaveNote({ ...tileAnchor(optionSpot(set, option), { fx: 0.5, fy: 0.5 }), note }, () => openTalk('notes'))
}
