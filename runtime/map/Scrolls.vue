<script setup lang="ts">
// What scrolls on the enlarged page, over the copy of it that is drawn (copies.ts). The copy takes no input itself: over each
// part that scrolls lies an empty one that does, and the copy goes along. The glow on the next step's control is on that
// control in the copy, wherever it goes.
// All of it is a step above the frames it lies on: else the wheel goes to those in Safari, though they take no input.
import { computed, ref, shallowRef, watch } from 'vue'
import { PAGE, type Rect } from './layout'
import type { NextStep } from './peek'
import { scrollersOf, type Scroller } from './scrollers'
import NextGlow from './NextGlow.vue'

const props = defineProps<{ page: Document | null; scale: number; glows: NextStep[]; beat: number }>()
const emit = defineEmits<{ page: []; next: [key: string] }>()

const parts = shallowRef<Scroller[]>([])
// Each glow's control on the copy, and where it was when the picture was taken.
type Held = { el: Element; x: number; y: number; part?: Scroller }
const held = shallowRef(new Map<string, Held>())
const steps = ref(0)
function hold() {
	const { page } = props
	const on = new Map<string, Held>()
	for (const { key, at } of page ? props.glows : []) {
		const el = page!.elementFromPoint(at!.x + at!.w / 2, at!.y + at!.h / 2)
		if (!el) continue
		const { left, top } = el.getBoundingClientRect()
		on.set(key, { el, x: left, y: top, part: parts.value.find((p) => p.el.contains(el)) })
	}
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
const lit = computed(() => {
	void steps.value
	return props.glows.map(({ key, name, at }) => {
		const on = held.value.get(key)
		const now = on?.el.getBoundingClientRect()
		const clip = on?.part?.at ?? { x: 0, y: 0, ...PAGE }
		return { key, name, clip, at: { ...at!, x: at!.x - clip.x + (now ? now.left - on!.x : 0), y: at!.y - clip.y + (now ? now.top - on!.y : 0) } }
	})
})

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
</template>
