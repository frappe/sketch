<script setup lang="ts">
// An agent's labels on the page (annotate.ts `labels`): each a small gray tag with its title, on top of its area's
// top-left corner, or just inside it where the page has no room above. No number and no box at rest. Hovered, focused,
// open, or its row in the list hovered, it outlines its area with a thin gray line and says a title that was cut in
// full. Only a label whose own area is on the page has a tag (review.ts); under the page's open dialog it waits, hidden.
// A click opens it, to read or delete, as a pin's does.
import { computed, reactive } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { labels, notes, type Note } from './annotate'
import { hasArea, isHere, reviewBoxes, reviewFocus } from './review'
import { phone, view } from './view'
import type { Rect } from '../shared/protocol'

const props = defineProps<{ route: string; selected?: string }>()
const emit = defineEmits<{ open: [note: Note, x: number, y: number] }>()

const { width: vw } = useWindowSize()
const TAG_H = 20
const TAG_MAX = 160
const GAP = 4
// A finding's pin on the same corner (ReviewBoxes.vue): 28px wide with its ring, its tip on the corner.
const PIN = 28

const on = (n: Note) => reviewFocus.hover === n.id || props.selected === n.id
// A tag's width at rest, so it stays on screen and the next one on its corner sits beside it.
const widths = reactive<Record<string, number>>({})
const measure = (n: Note) => (el: unknown) => {
	const w = el instanceof HTMLElement && !on(n) ? el.offsetWidth : 0
	if (w && widths[n.id] !== w) widths[n.id] = w
}

const areaOf = (n: Note) => {
	const b = isHere(n, props.route) ? reviewBoxes.get(n.id) : undefined
	return b?.rect && !b.behind ? { rect: b.rect, exact: b.kind === 'exact' } : null
}
type Tag = { n: Note; area: Rect; x: number; y: number; above: boolean; room: number }
const tags = computed<Tag[]>(() => {
	const top = phone.value ? view.oy : 0
	const right = (phone.value ? view.ox + view.w : vw.value) - GAP
	const taken = notes.value.flatMap((n) => {
		const at = hasArea(n) ? areaOf(n) : null
		return at ? [{ x: at.rect.x - PIN / 2, y: at.rect.y - TAG_H, w: PIN }] : []
	})
	const out: Tag[] = []
	for (const n of labels.value) {
		const at = areaOf(n)
		if (!at?.exact) continue
		const { rect: area } = at
		const w = widths[n.id] ?? TAG_MAX
		const above = area.y - TAG_H >= top
		const y = above ? area.y - TAG_H : area.y
		let x = area.x
		for (let hit; (hit = taken.find((t) => Math.abs(t.y - y) < TAG_H && x < t.x + t.w && t.x < x + w)); ) x = hit.x + hit.w + GAP
		x = Math.max(GAP, Math.min(x, right - w))
		taken.push({ x, y, w })
		out.push({ n, area, x, y, above, room: right - x })
	}
	return out
})

// A mouse or the keyboard; touch has no hover, a tap opens the tag as a click.
function enter(n: Note, e?: PointerEvent) {
	if (!e || e.pointerType === 'mouse') reviewFocus.hover = n.id
}
const leave = () => (reviewFocus.hover = '')
</script>

<template>
	<!-- One above its area hangs from the area's edge, so a long title wraps up, off the area. -->
	<template v-for="t in tags" :key="t.n.id">
		<div
			v-if="on(t.n)"
			data-label-area
			class="pointer-events-none fixed z-[2147482994] rounded-5 border border-outline-gray-4"
			:style="{ left: `${t.area.x}px`, top: `${t.area.y}px`, width: `${t.area.w}px`, height: `${t.area.h}px` }"
			aria-hidden="true"
		/>
		<button
			:ref="measure(t.n)"
			type="button"
			data-label-tag
			:aria-label="`Label: ${t.n.note}`"
			class="pointer-events-auto fixed min-h-5 rounded-4 border border-outline-gray-2 bg-surface-gray-2 px-1.5 py-px text-left text-xs text-ink-gray-7 outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			:class="[on(t.n) ? 'z-[2147482996]' : 'z-[2147482994] truncate', t.above && '-translate-y-full']"
			:style="{ left: `${t.x}px`, top: `${t.area.y}px`, maxWidth: `${on(t.n) ? t.room : TAG_MAX}px` }"
			@mousedown.prevent
			@pointerenter="enter(t.n, $event)"
			@pointerleave="leave"
			@focus="enter(t.n)"
			@blur="leave"
			@click.stop="emit('open', t.n, t.x, t.y)"
		>
			{{ t.n.note }}
		</button>
	</template>
</template>
