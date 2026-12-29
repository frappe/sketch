<script setup lang="ts">
// The pins on the canvas's tiles, in its own world, so a pan moves them with it: a comment's while commenting, a note's while
// noting, and none while looking around. A pin keeps its size on screen. One that would lie over another steps to the right,
// with a small gap, so each can be reached. The place a new one is being written for has a pin too, and one that was typed and
// not sent keeps it as a draft.
import { computed } from 'vue'
import { noteNumber, notes, type Note } from '../shell/annotate'
import { matching, plain, spotOfThread, type Thread } from '../shell/comments'
import { host } from '../shell/host'
import PinShape from '../shell/PinShape.vue'
import { bodyAt, layout, vSized } from './camera'
import { placeOf } from './elements'
import { box, held, isSaved, openDraft, openNoteAt, openThreadAt, pinsOf, tileHere } from './talk'

type Pin = { id: string; kind: 'comment' | 'note'; key: string; fx: number; fy: number; thread?: Thread; note?: Note; draft?: boolean; held?: boolean }
const onTile = (key: string | null, anchor: Parameters<typeof placeOf>[1], pin: Omit<Pin, 'key' | 'fx' | 'fy'>): Pin[] => (key ? [{ ...pin, key, ...placeOf(key, anchor) }] : [])
// The words of a draft, or of a change to a saved note.
const heldOf = (id: string) => held.value.find((h) => h.id === id || h.note === id)?.text
const pins = computed<Pin[]>(() => {
	const kind = pinsOf.value
	const b = box.value
	const draft: Pin[] = b?.anchor && b.key && layout.value?.tiles.has(b.key) ? [{ id: 'draft', kind: b.kind, key: b.key, fx: b.fx, fy: b.fy, draft: true }] : []
	const kept = held.value.flatMap(({ id, kind: of, anchor: a, note }) => (of === kind && a?.tile && !isSaved(note) ? onTile(tileHere({ route: a.route, tile: a.tile }), a, { id, kind, held: true }) : []))
	if (kind === 'comment')
		return [
			...matching.value.flatMap((t) => {
				const spot = spotOfThread(t)
				return spot ? onTile(tileHere(spot), t.anchor, { id: t.id, kind, thread: t }) : []
			}),
			...kept,
			...draft,
		]
	if (kind === 'note')
		return [...notes.value.flatMap((n) => (n.tile ? onTile(tileHere({ route: n.route, tile: n.tile }, n.id), n, { id: n.id, kind, note: n, held: !!heldOf(n.id) }) : [])), ...kept, ...draft]
	return []
})
const draftNumber = computed(() => notes.value.filter((n) => n.tile).length + 1)

// A comment's pin with its ring is 32px wide on screen, a note's 28px.
const WIDTH = { comment: 32, note: 28 }
const GAP = 4
const steps = computed(() => {
	const list = pins.value
	let at = 0
	let by = new Map<string, number>()
	return (id: string, k: number) => {
		if (k !== at) {
			at = k
			by = new Map()
			const placed: { x: number; y: number }[] = []
			for (const p of list) {
				const b = bodyAt(p.key, k)
				// The draft is exactly where the click was, over whatever is there.
				if (!b || p.draft) continue
				const [from, y, w] = [(b.x + b.w * p.fx) * k, (b.y + b.h * p.fy) * k, WIDTH[p.kind]]
				let x = from
				const over = () => placed.find((q) => Math.abs(q.x - x) < w && Math.abs(q.y - y) < w)
				for (let hit = over(); hit; hit = over()) x = hit.x + w + GAP
				placed.push({ x, y })
				by.set(p.id, x - from)
			}
		}
		return by.get(id) ?? 0
	}
})
const sized = (id: string) => (k: number) => ({ transform: `scale(${1 / k}) translateX(${steps.value(id, k)}px)` })
const place = (p: Pin) => {
	const l = layout.value!
	const b = l.tiles.get(p.key)!.body
	const row = l.flow?.row.get(p.key)
	return { left: `${b.x + b.w * p.fx}px`, top: row ? `calc(${row} * var(--pitch) + ${b.h * p.fy}px)` : `${b.y + b.h * p.fy}px` }
}

const isOpen = (p: Pin) => p.draft || (p.thread ? box.value?.thread === p.id : !!p.note && box.value?.note === p.id)
const isMuted = (p: Pin) => (p.thread ? p.thread.resolved : !!p.note?.sent)
function open(p: Pin) {
	if (p.thread) openThreadAt(p.thread, p.key)
	else if (p.note) openNoteAt(p.note, p.key)
	else if (p.held) openDraft(p.id, p.key)
}
const replies = (n: number) => (n ? `, ${n} ${n === 1 ? 'reply' : 'replies'}` : '')
const label = (p: Pin) => {
	if (p.held) return `Draft ${p.kind}: ${heldOf(p.id)?.slice(0, 80) ?? ''}`
	return p.thread ? `Comment from ${p.thread.name}${replies(p.thread.replies.length)}: ${plain(p.thread.text).slice(0, 80)}` : `Note ${noteNumber(p.note!)}: ${p.note!.note.slice(0, 80)}`
}
</script>

<template>
	<TransitionGroup enter-from-class="opacity-0" enter-active-class="transition-opacity duration-150 motion-reduce:transition-none">
		<div v-for="p in pins" :key="p.id" v-sized="sized(p.id)" class="absolute z-[6] size-0 origin-top-left" :class="isOpen(p) ? 'z-[7]' : ''" :style="place(p)">
			<component
				:is="p.draft ? 'span' : 'button'"
				:type="p.draft ? undefined : 'button'"
				data-no-pan
				:data-annotate-pin="p.draft ? undefined : ''"
				:data-unread="p.thread?.unread ? '' : undefined"
				:aria-label="p.draft ? undefined : label(p)"
				:aria-hidden="p.draft ? 'true' : undefined"
				class="absolute left-0 top-0 flex -translate-x-1/2 items-center justify-center outline-none transition-transform duration-150 ease-out focus-visible:ring-2 focus-visible:ring-outline-gray-5 motion-reduce:transition-none"
				:class="[
					p.kind === 'comment' ? 'size-7 origin-[50%_34px] -translate-y-[34px]' : 'size-6 origin-[50%_29px] -translate-y-[29px]',
					p.draft ? 'pointer-events-none' : 'cursor-pointer rounded-full',
					isOpen(p) ? 'scale-[1.15] motion-reduce:scale-100' : 'hover:scale-110 motion-reduce:hover:scale-100',
					isMuted(p) ? 'opacity-60' : '',
				]"
				@click.stop="p.draft || open(p)"
			>
				<PinShape :kind="p.kind" :username="p.thread ? p.thread.author : host.me" :number="p.note ? noteNumber(p.note) : draftNumber" :muted="isMuted(p)" :selected="isOpen(p)" :draft="p.held" />
				<span v-if="p.thread?.unread" class="absolute -right-0.5 -top-0.5 size-2 rounded-full bg-surface-blue-6 ring-2 ring-[color:var(--surface-base)]" aria-hidden="true" />
			</component>
		</div>
	</TransitionGroup>
</template>
