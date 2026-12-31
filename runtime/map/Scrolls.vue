<script setup lang="ts">
// What scrolls on the enlarged page, over the copy of it that is drawn (copies.ts). The copy takes no input itself: over each
// part that scrolls lies an empty one that does, and the copy goes along. The glow on the next step's control is on that
// control in the copy, wherever it goes, and so is the outline of the part the tile was about.
// All of it is a step above the frames it lies on: else the wheel goes to those in Safari, though they take no input.
import { computed, ref, shallowRef, watch } from 'vue'
import { PAGE, type Rect } from './layout'
import { PART_EDGE } from './model'
import type { NextStep } from './peek'
import { scrollersOf, type Scroller } from './scrollers'
import NextGlow from './NextGlow.vue'

const props = defineProps<{ page: HTMLElement | null; scale: number; part?: Rect; glows: NextStep[]; beat: number }>()
const emit = defineEmits<{ page: []; next: [key: string] }>()

const parts = shallowRef<Scroller[]>([])
// Each glow's control on the copy, and where it was when the picture was taken. The part's is PART.
type Held = { el: Element; x: number; y: number; part?: Scroller }
const PART = ''
const held = shallowRef(new Map<string, Held>())
const steps = ref(0)
const middle = (page: HTMLElement, { x, y, w, h }: Rect) => page.ownerDocument.elementFromPoint(x + w / 2, y + h / 2)
// The first that is as large as the part, which has an edge round it: one that only scrolls inside of it does not move it.
function around(el: Element | null, part: Rect) {
	const edge = 2 * PART_EDGE + 1
	const holds = ({ width, height }: DOMRect) => width >= part.w - edge && height >= part.h - edge
	while (el && !holds(el.getBoundingClientRect())) el = el.parentElement
	return el
}
function hold() {
	const { page, part } = props
	const on = new Map<string, Held>()
	const take = (key: string, el: Element | null) => {
		if (!el) return
		const { left, top } = el.getBoundingClientRect()
		on.set(key, { el, x: left, y: top, part: parts.value.find((p) => p.el !== el && p.el.contains(el)) })
	}
	if (page) for (const { key, at } of props.glows) take(key, middle(page, at!))
	if (page && part) take(PART, around(middle(page, part), part))
	held.value = on
}
watch(
	() => props.page,
	(page) => {
		parts.value = page ? scrollersOf(page) : []
		hold()
	},
	{ immediate: true },
)

const px = (n: number) => `${n * props.scale}px`
const place = ({ x, y, w, h }: Rect) => ({ left: px(x), top: px(y), width: px(w), height: px(h) })
// Cut off at the edge of the part it scrolls in.
function nowAt<T extends Rect>(key: string, at: T) {
	const on = held.value.get(key)
	const now = on?.el.getBoundingClientRect()
	const clip = on?.part?.at ?? { x: 0, y: 0, ...PAGE }
	return { clip, at: { ...at, x: at.x - clip.x + (now ? now.left - on!.x : 0), y: at.y - clip.y + (now ? now.top - on!.y : 0) } }
}
const lit = computed(() => (void steps.value, props.glows.map(({ key, name, at }) => ({ key, name, ...nowAt(key, at!) }))))
// The edge round the part ends where that scrolls, as it does at the page's own edge, so it is whole until the page moves.
function tucked(part: Rect): Rect {
	const box = held.value.get(PART)?.part?.at
	if (!box) return part
	const side = (from: number, size: number, start: number, room: number) => {
		const [to, end] = [from + size, start + room]
		const a = from < start && from + PART_EDGE >= start - 1 ? start : from
		return [a, (to > end && to - PART_EDGE <= end + 1 ? end : to) - a]
	}
	const [[x, w], [y, h]] = [side(part.x, part.w, box.x, box.w), side(part.y, part.h, box.y, box.h)]
	return { x, y, w, h }
}
const outline = computed(() => (void steps.value, props.part && nowAt(PART, tucked(props.part))))

// Where the copy is, at first and when the window changes size.
const els = ref<HTMLElement[]>([])
const vStart = {
	mounted: (el: HTMLElement, { value }: { value: Element }) => (el.scrollTop = value.scrollTop * props.scale),
}
watch(
	() => props.scale,
	(now, was) => els.value.forEach((el) => (el.scrollTop *= now / was)),
	{ flush: 'post' },
)
function onScroll(e: Event, { el }: Scroller) {
	el.scrollTop = (e.target as HTMLElement).scrollTop / props.scale
	steps.value++
}

// By the wheel over something that does not scroll itself, or by the keys: the part under the pointer, or the largest.
function scrollBy(dy: number, at?: { x: number; y: number }) {
	const el = at
		? els.value.find((e) => {
				const r = e.getBoundingClientRect()
				return at.x >= r.left && at.x < r.right && at.y >= r.top && at.y < r.bottom
			})
		: els.value[0]
	el?.scrollBy({ top: dy })
}
defineExpose({ scrollBy, page: () => (els.value[0]?.clientHeight ?? 0) * 0.85 })
</script>

<template>
	<div
		v-for="part in parts"
		:key="`${part.at.x} ${part.at.y}`"
		ref="els"
		v-start="part.el"
		data-scrolls
		tabindex="-1"
		class="absolute z-[1] overflow-y-auto overflow-x-hidden overscroll-contain outline-none"
		:style="place(part.at)"
		@scroll="onScroll($event, part)"
		@click="emit('page')"
	>
		<div :style="{ height: px(part.at.h + part.more) }" />
	</div>
	<div v-for="n in lit" :key="n.key" class="pointer-events-none absolute z-[1] overflow-hidden" :style="place(n.clip)">
		<NextGlow :key="beat" class="pointer-events-auto" :at="n.at" :scale="scale" :name="n.name" @click="emit('next', n.key)" />
	</div>
	<!-- The part the tile was about, for a moment: from there the eye takes in the rest of the page. -->
	<div v-if="outline" class="pointer-events-none absolute z-[1] overflow-hidden" :style="place(outline.clip)" aria-hidden="true">
		<div class="peek-part absolute rounded-[8px] border-2 border-outline-blue-6" :style="place(outline.at)" />
	</div>
</template>

<style scoped>
.peek-part {
	animation: peek-part 1600ms ease-out 200ms both;
}
@keyframes peek-part {
	from {
		opacity: 0;
	}
	12%,
	65% {
		opacity: 1;
	}
	to {
		opacity: 0;
	}
}
</style>
