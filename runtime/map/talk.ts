// Comments and notes on the canvas's tiles: the tool in hand, the box that is open beside a pin, and the way to a thread or a
// note from a list or a link. What a thread and a note are, the calls and the boxes themselves are the viewer's
// (runtime/shell/comments.ts, annotate.ts, notes.ts).
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { addNote, notes, removeNote, updateNote, type Note } from '../shell/annotate'
import { canvas } from '../shell/canvas'
import { load, openThread, read, spotOfThread, startListening, stopListening, threadById, type Anchor, type Thread } from '../shell/comments'
import { host } from '../shell/host'
import { restoreNotes, refreshNotes, startSaving } from '../shell/notes'
import { initBadges } from '../shell/badges'
import { tileAnchor } from '../shell/tiles'
import { routeOfRow } from '../shell/tweaks'
import { tileLabel, type TileRef, type TileSpot } from '../shared/tiles'
import { askKey, asks } from './asks'
import { boot, canComment, canNote, prototypeUrl } from './boot'
import { layout, showTile, view } from './camera'
import { aimAt, placeOf, ready, targetAt, type Aim } from './elements'
import { pending } from './model'
import { onReturn, recording } from './recording'
import { exists, spotOf, tilesOf } from './spots'
import { goTo, leaveSheet, pickedFlow, saved, setPanel, state, type Talk, type Tool } from './store'

// ---- Who is here (Shell.vue does the same on the prototype's own page)
export function initTalk() {
	Object.assign(host, { name: boot.name, title: boot.title.trim(), role: canNote ? boot.role : canComment ? 'reader' : 'guest', me: boot.me?.username ?? '', openCount: Number(boot.comments_open) || 0 })
	Object.assign(canvas, { open: true, exists })
	initBadges(boot.badges, canComment)
	if (canNote) {
		restoreNotes(boot.annotations, boot.annotations_epoch)
		startSaving()
		// The agent has written to the prototype, and may have applied the notes and cleared them.
		watch(
			() => recording.value?.stamp,
			(_, was) => was && refreshNotes(),
		)
		onReturn(() => void refreshNotes())
	}
	// How many threads are open is known once they are read: the server cannot know whose tile has gone.
	if (canComment) void load(true)
}

// ---- The tools, and the two lists of the panel
export const pinsOf = computed<'comment' | 'note' | ''>(() => {
	if (state.tool !== 'select') return state.tool
	return state.talk === 'comments' ? 'comment' : state.talk === 'notes' ? 'note' : ''
})
watch(
	() => pinsOf.value === 'comment',
	(on) => canComment && (on ? startListening() : stopListening()),
)
export const toolsFor = computed<Tool[]>(() => ['select', ...(canComment ? ['comment' as const] : []), ...(canNote ? ['note' as const] : [])])
export function pickTool(tool: Tool) {
	if (!toolsFor.value.includes(tool) || state.tool === tool) return
	close()
	state.tool = tool
	state.picking = false
	state.second = null
}
// The list and its tool come together: a click on a tile then adds to what is listed. Another view of the panel puts the tool down.
export function openTalk(talk: Talk) {
	setPanel(true)
	if (state.talk === talk) return
	state.talk = talk
	// A tweak is made on the live page, so there is no tool for it here.
	pickTool(talk === 'comments' ? 'comment' : talk === 'notes' ? 'note' : 'select')
}
watch(
	() => state.talk,
	(now, was) => !now && was && pickTool('select'),
	{ flush: 'sync' },
)

// ---- The box
// `was`: the saved note as it was opened, as the agent can clear it while it is being changed.
// `key`, `fx`, `fy`: the place on a tile it stands at. `at`: a place on the screen instead, for a thread whose tile has gone.
export type Box = { kind: 'comment' | 'note'; key: string; fx: number; fy: number; at?: { x: number; y: number }; place: string; anchor?: Anchor; thread?: string; note?: string; was?: Note }
export const box = shallowRef<Box | null>(null)
export const words = ref('')
// A box of its own each time, so nothing of the last one is left in it.
export const boxTurn = ref(0)
export const boxThread = computed(() => threadById(box.value?.thread))
function show(next: Box, text = '') {
	close()
	box.value = next
	words.value = text
	boxTurn.value++
}
// Words that were typed and not sent or saved, until the page reloads. A new comment or note is a Draft pin. A saved note
// that was being changed (`note`) wears the look of one, and opens with them. When the agent has cleared that note, they are
// a new note in its place.
type Held = { id: string; kind: Box['kind']; text: string; anchor?: Anchor; note?: string }
export const held = ref<Held[]>([])
// Whatever closes a box keeps its words.
export function close() {
	const b = box.value
	if (b && words.value.trim() && (b.note ? unsaved(b) : b.anchor)) held.value = [...held.value, { id: `draft-${Date.now()}`, kind: b.kind, text: words.value, anchor: b.anchor ?? anchorOf(b.was), note: b.note }]
	drop()
}
function anchorOf(n?: Note): Anchor | undefined {
	if (!n) return
	// Without `source`: the words are now the person's own, and the next review replaces only its own findings.
	const { id: _id, note: _note, createdAt: _at, sent: _sent, source: _source, title: _title, fix: _fix, ...anchor } = n
	return anchor
}
export const isSaved = (note?: string) => notes.value.some((n) => n.id === note)
function drop() {
	box.value = null
	words.value = ''
	aim.value = null
}
function take(h?: Held) {
	held.value = held.value.filter((x) => x !== h)
	return h?.text
}
// The Cancel button of a saved note is what gives up a change to it.
export const cancelNote = () => (box.value?.note ? drop() : close())
// What a box is about, in its first line. A page is its name: beside no other tile of it, "Default" says nothing.
const titleOf = (tile: TileRef) => (tile.kind === 'default' ? tile.page || 'Default' : tileLabel(tile))
const unsaved = (b: Box) => b.kind === 'note' && (b.note ? words.value !== (notes.value.find((n) => n.id === b.note) ?? b.was)?.note : !!words.value.trim())
// The first click outside a box only closes it; a note with words that are not saved stays open. True when the click was that.
export function clickOutside() {
	if (!box.value) return false
	if (!unsaved(box.value)) close()
	return true
}
watch(
	() => [box.value?.thread, box.value?.note] as const,
	([thread]) => {
		openThread.value = thread ?? null
		if (thread) read(thread)
	},
)
// The thread that is open was deleted, here or by somebody else.
watch(boxThread, (now, was) => was && !now && box.value?.thread === was.id && close())

// ---- What is under the pointer while a tool is in hand: the element a click would be on
export const aim = shallowRef<Aim | null>(null)
let pointed: string | null = null
export function takeAim(key: string | null, fx = 0, fy = 0) {
	pointed = key && [key, fx, fy].join()
	if (box.value) return
	const next = key && state.tool !== 'select' ? aimAt(key, fx, fy) : null
	if (next?.key !== aim.value?.key || next?.el !== aim.value?.el) aim.value = next
	// The first time over a tile, what is on it is still to come.
	const now = pointed
	if (key && !next) void ready(key).then((all) => all.length && pointed === now && !aim.value && !box.value && state.tool !== 'select' && (aim.value = aimAt(key, fx, fy)))
}
watch(
	() => [state.tool, state.view, view.moving],
	() => (aim.value = null),
)

// A click on a tile with a tool in hand. It is on the element there, which stays outlined while the box is open.
export function placeOn(key: string, fx: number, fy: number) {
	if (clickOutside() || state.tool === 'select') return
	const anchor = openNew(key, fx, fy)
	if (anchor)
		void targetAt(key, fx, fy).then((target) => {
			if (!target || box.value?.anchor !== anchor) return
			anchor.target = target
			aim.value = aimAt(key, fx, fy)
		})
}
function openNew(key: string, fx: number, fy: number) {
	const spot = spotOf(key)
	if (!spot || state.tool === 'select') return null
	const anchor = tileAnchor(spot, { fx, fy })
	show({ kind: state.tool, key, fx, fy, place: titleOf(spot.tile), anchor })
	return anchor
}
// From the menu or a key: about the tile, not about one element of it.
export function leaveOn(tool: 'comment' | 'note', key: string) {
	pickTool(tool)
	if (!clickOutside()) openNew(key, 0.5, 0.4)
}
export function saveNote() {
	const b = box.value
	const note = words.value.trim()
	if (!b || !note) return
	if (b.note && isSaved(b.note)) updateNote(b.note, note)
	else addNote({ ...(b.anchor ?? anchorOf(b.was))!, note })
	drop()
}
export function deleteNote() {
	if (box.value?.note) removeNote(box.value.note)
	drop()
}
// A thread just started stays open, as itself.
export function onCreated(t: Thread) {
	words.value = ''
	if (box.value) box.value = { ...box.value, anchor: undefined, thread: t.id }
}
// "Add to notes" on a thread: the note box opens on its words, in the same place. Nothing is saved until the person does.
export function toNote(d: { note: string; anchor: Anchor }) {
	const b = box.value
	if (!b) return
	pickTool('note')
	const { picks: _, ...anchor } = d.anchor
	show({ ...b, kind: 'note', thread: undefined, anchor, place: anchor.tile ? titleOf(anchor.tile) : b.place }, d.note)
}

// ---- Pins
// The tile of the view on show that a pin is on. A state that is asked for has a tile of its own.
export function tileHere(spot: TileSpot, note?: string): string | null {
	const tiles = layout.value?.tiles
	if (!tiles) return null
	const ask = note && asks.value.find((a) => a.note === note)
	if (ask) for (const at of tilesOf(spot)) if (tiles.has(askKey(at.pick, ask.state))) return askKey(at.pick, ask.state)
	return tilesOf(spot).find((at) => at.view === state.view && (at.view !== 'flows' || at.pick === pickedFlow.value?.id) && tiles.has(at.key))?.key ?? null
}
export function openThreadAt(t: Thread, key: string) {
	show({ kind: 'comment', key, ...placeOf(key, t.anchor), place: '', thread: t.id })
}
function showNote(n: Note, at: Pick<Box, 'key' | 'fx' | 'fy' | 'at'>) {
	// It may be the one that is open.
	close()
	show({ kind: 'note', ...at, place: n.tile ? titleOf(n.tile) : '', note: n.id, was: n }, take(held.value.find((h) => h.note === n.id)) ?? n.note)
}
export const openNoteAt = (n: Note, key: string) => showNote(n, { key, ...placeOf(key, n) })
export function openDraft(id: string, key: string) {
	const d = held.value.find((h) => h.id === id)
	if (!d?.anchor) return
	const { kind, anchor } = d
	show({ kind, key, ...placeOf(key, anchor), place: kind === 'note' && anchor.tile ? titleOf(anchor.tile) : '', anchor }, take(d))
}

// ---- From a list or a link
// The tile a spot is on, brought into view: where the person is when it is there, else its own view. Null when it has gone.
async function reach(spot: TileSpot, note?: string) {
	leaveSheet()
	let key = tileHere(spot, note)
	if (!key) {
		const at = tilesOf(spot)[0]
		if (!at) return null
		goTo({ view: at.view, pick: at.pick, at: null }, true)
		await nextTick()
		key = tileHere(spot, note)
	}
	if (key) {
		showTile(key)
		await ready(key)
	}
	return key
}
const beside = (row?: HTMLElement) => {
	const r = row?.getBoundingClientRect()
	return r?.width ? { x: r.right, y: r.top } : { x: innerWidth / 2, y: innerHeight / 3 }
}
// A thread on the live page opens there.
export async function chooseThread(t: Thread, row?: HTMLElement) {
	const spot = spotOfThread(t)
	if (!spot) return location.assign(prototypeUrl(t.anchor.route, { comment: t.id }))
	const at = beside(row)
	const key = await reach(spot)
	if (key) openThreadAt(t, key)
	else show({ kind: 'comment', key: '', fx: 0, fy: 0, at, place: '', thread: t.id })
}
export async function chooseNote(n: Note, row?: HTMLElement) {
	if (!n.tile) return location.assign(prototypeUrl(n.route))
	const at = beside(row)
	const key = await reach({ route: n.route, tile: n.tile }, n.id)
	if (key) openNoteAt(n, key)
	else showNote(n, { key: '', fx: 0, fy: 0, at })
}
// A tweak is on an element of the live page, and opens there.
export const chooseTweak = (id: string) => location.assign(prototypeUrl(routeOfRow(id), { tweak: id }))
// `?comment=<id>` from a mail or a badge, `?note=<id>` from the prototype's own list: used once, when the canvas and the pin
// are both there. Its option may still be on its way.
export function openLinked() {
	const { comment, note } = saved
	if (!(comment && canComment) && !(note && canNote)) return
	const stop = watch(
		[() => (comment ? threadById(comment) : null), () => notes.value.find((n) => n.id === note), () => layout.value, pending],
		([t, n, l, waiting]) => {
			if ((!t && !n) || !l || l.kind === 'empty') return
			const spot = t ? spotOfThread(t) : n!.tile ? { route: n!.route, tile: n!.tile } : null
			if (spot && !tilesOf(spot).length && waiting) return
			void nextTick(() => stop())
			openTalk(t ? 'comments' : 'notes')
			void nextTick(() => (t ? chooseThread(t) : chooseNote(n!)))
		},
		{ immediate: true },
	)
}
// Back from signing in to comment: the tool is in hand.
export function signIn() {
	const here = new URL(location.href)
	here.searchParams.set('commenting', '1')
	// As on the prototype's own page (runtime/shell/Toolbar.vue).
	here.searchParams.delete('key')
	location.assign(`/api/method/sketch.api.sign_in_to_comment?back=${encodeURIComponent(here.pathname + here.search + here.hash)}`)
}
export function openCommenting() {
	const url = new URL(location.href)
	if (url.searchParams.get('commenting') !== '1') return
	url.searchParams.delete('commenting')
	history.replaceState(history.state, '', url)
	if (canComment) pickTool('comment')
}
