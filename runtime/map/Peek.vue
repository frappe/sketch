<script setup lang="ts">
// One tile grown to the middle of the window, so its page can be looked at in full without leaving the canvas. The map is
// dimmed, blurred and out of reach. Left and right step to the tile before and after; on a step of a flow the control that
// leads on glows, and a click on it goes there. A page that scrolls in the prototype scrolls here too. An option or a state
// becomes the prototype's own page a moment after it opens, where its address alone shows it.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { Badge, Button, Tooltip } from 'frappe-ui'
import type { Spot } from '../record/types'
import { typing } from '../shared/dom'
import { askDelete } from './deleting'
import { tileEl } from './keys'
import { PAGE, type Rect } from './layout'
import { bar, canvasColours, surface } from './look'
import { openPrototype } from './menu'
import { optionAt, shownOf } from './model'
import { canDelete } from './options'
import { peek, peekBefore, peekGo, peekIndex, peekItem, peekItems, peekNext, peekTo } from './peek'
import { copyAt } from './recording'
import { narrow, state } from './store'
import Live from './Live.vue'
import Pic from './Pic.vue'
import ProblemMark from './ProblemMark.vue'
import Scrolls from './Scrolls.vue'

const root = ref<HTMLElement>()
const frame = ref<HTMLElement>()
const shade = ref<HTMLElement>()

// As large as fits with room for the pill under the page, and never past the page's own size. It stands on whole pixels, or the
// browser moves the picture to one and what is placed on it is off by a part of one.
const { width, height } = useWindowSize()
const side = computed(() => (narrow.value ? 16 : 64))
const PILL_ROOM = 64
const STEP = 8 // of its width: its height is whole then too
const scale = computed(() => {
	const fits = Math.min(1, (width.value - side.value * 2) / PAGE.w, (height.value - side.value - PILL_ROOM) / PAGE.h)
	return (Math.floor((fits * PAGE.w) / STEP) * STEP) / PAGE.w
})
const box = computed(() => {
	const [w, h] = [PAGE.w * scale.value, PAGE.h * scale.value]
	return { w, h, x: Math.round((width.value - w) / 2), y: Math.round(side.value + (height.value - side.value - PILL_ROOM - h) / 2) }
})

const outline = computed(() => {
	const p = peekItem.value?.part
	const px = (n: number) => `${n * scale.value}px`
	return p && { left: px(p.x), top: px(p.y), width: px(p.w), height: px(p.h) }
})
// Two ways on that start at the same control are one spot, and it takes the first.
const same = (a: Spot, b: Spot) => a.x === b.x && a.y === b.y && a.w === b.w
const glows = computed(() => (peekItem.value?.next ?? []).filter((n, i, all) => n.at && all.findIndex((m) => m.at && same(m.at, n.at!)) === i))
// A click beside the glow makes it show itself again. On a page with nothing to point at, a click anywhere goes on.
const beat = ref(0)
function onPage() {
	const next = peekItem.value?.next ?? []
	if (glows.value.length) beat.value++
	else if (next.length) go(() => peekTo(next[0].key))
}

// ---- It grows out of its tile and shrinks back into it.
const MOTION = { duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 200, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)', fill: 'both' as const }
// The page drawn so that what the tile shows of it is right over the tile, and the rest cut off: a part of any proportions
// grows into its page without being stretched.
function asOn(r: DOMRect): Keyframe {
	const at = optionAt(peek.value)
	const b = box.value
	const px = (p: Rect) => ({ x: p.x * scale.value, y: p.y * scale.value, w: p.w * scale.value, h: p.h * scale.value })
	const p = px(at?.set.isPart ? shownOf(at.set, at.option) : { x: 0, y: 0, ...PAGE })
	const by = Math.min(r.width / p.w, r.height / p.h)
	const [w, h] = [r.width / by, r.height / by]
	const [x, y] = [p.x + (p.w - w) / 2, p.y + (p.h - h) / 2]
	return { transform: `translate(${r.left - b.x - x * by}px, ${r.top - b.y - y * by}px) scale(${by})`, clipPath: `inset(${y}px ${b.w - x - w}px ${b.h - y - h}px ${x}px round 0px)` }
}
function fly(out: boolean) {
	const steps = (from: Keyframe, to: Keyframe) => (out ? [to, from] : [from, to])
	const r = peek.value ? tileEl(peek.value)?.querySelector('[data-page]')?.getBoundingClientRect() : undefined
	const inSight = r && r.right > 0 && r.bottom > 0 && r.left < width.value && r.top < height.value
	frame.value!.animate(inSight ? steps(asOn(r), { transform: 'none', clipPath: 'inset(-80px round 10px)' }) : steps({ opacity: 0 }, { opacity: 1 }), MOTION)
	return shade.value!.animate(steps({ opacity: 0 }, { opacity: 1 }), MOTION).finished
}
const closing = ref(false)
// The page that can be used, and is no picture any more.
const liveKey = ref('')
watch(peek, () => (liveKey.value = ''))
const go = (step: () => void) => closing.value || step()
async function close() {
	if (closing.value) return
	closing.value = true
	await fly(true).catch(() => {})
	peek.value = null
}
// A newer recording can be without this page.
watch(peekItem, (item) => item || (peek.value = null))

// The rest of the page is out of reach, and gets the focus back on the tile.
let last = peek.value
watch(peek, (key) => (last = key ?? last), { flush: 'sync' })
const others: Element[] = []
onMounted(() => {
	for (const el of root.value!.parentElement!.children) if (el !== root.value && !el.hasAttribute('inert')) others.push(el)
	others.forEach((el) => el.setAttribute('inert', ''))
	window.addEventListener('keydown', onKey, true)
	fly(false)
	root.value!.focus({ preventScroll: true })
})
onBeforeUnmount(() => {
	window.removeEventListener('keydown', onKey, true)
	others.forEach((el) => el.removeAttribute('inert'))
	if (last) tileEl(last)?.focus({ preventScroll: true })
})

// Tab stays in here.
function onTab(back: boolean) {
	const all = [...root.value!.querySelectorAll<HTMLElement>('button:not([disabled])')]
	const at = all.indexOf(document.activeElement as HTMLElement)
	all[at < 0 ? (back ? all.length - 1 : 0) : (at + (back ? -1 : 1) + all.length) % all.length].focus()
}
// The page scrolls where the prototype's does. The map behind it never moves, and a pinch does not zoom the browser.
const scrolls = ref<InstanceType<typeof Scrolls>>()
const page = shallowRef<Document | null>(null)
function onWheel(e: WheelEvent) {
	if (!e.ctrlKey && (e.target as Element).closest('[data-scrolls]')) return
	e.preventDefault()
	if (!e.ctrlKey) scrolls.value?.scrollBy(e.deltaY * (e.deltaMode === 1 ? 16 : 1), e)
}
const scroll = (by: number) => scrolls.value?.scrollBy(by)
const SCROLL: Record<string, () => void> = {
	ArrowDown: () => scroll(60),
	ArrowUp: () => scroll(-60),
	PageDown: () => scroll(scrolls.value?.page() ?? 0),
	PageUp: () => scroll(-(scrolls.value?.page() ?? 0)),
}
// Delete on an enlarged option, but not in a field: it goes back to its tile first, and the question is asked over the canvas.
async function onDelete() {
	const key = peek.value
	if (!key || closing.value || !canDelete(key)) return
	await close()
	await nextTick()
	askDelete(key)
}
function onKey(e: KeyboardEvent) {
	if ((e.key === 'Delete' || e.key === 'Backspace') && !typing(e.target) && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey && !e.shiftKey) return void onDelete()
	const act = SCROLL[e.key] ?? { Escape: close, ArrowLeft: () => go(() => peekGo(-1)), ArrowRight: () => go(() => peekGo(1)), Tab: () => onTab(e.shiftKey) }[e.key]
	if (!act) return
	e.preventDefault()
	e.stopPropagation()
	act()
}
const ROUND =
	'absolute flex size-10 items-center justify-center rounded-full border border-outline-gray-2 shadow-md outline-none hover:bg-surface-gray-2 focus-visible:ring-2 focus-visible:ring-outline-gray-4 disabled:opacity-40'
</script>

<template>
	<div
		ref="root"
		role="dialog"
		aria-modal="true"
		:aria-label="peekItem ? `Preview of ${peekItem.name}` : 'Preview'"
		tabindex="-1"
		class="fixed inset-0 z-[70] outline-none"
		:style="canvasColours"
		@wheel="onWheel"
	>
		<div ref="shade" class="absolute inset-0 bg-black/40 backdrop-blur-[6px]" @click="close" />

		<!-- Its edge is a ring: a border would take its width from the picture, and what is placed on that would be off. -->
		<div
			ref="frame"
			class="absolute isolate origin-top-left overflow-hidden rounded-[10px] bg-surface-base shadow-2xl ring-1 ring-outline-gray-2"
			:style="{ left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px` }"
		>
			<template v-if="peekItem">
				<div class="absolute inset-0" @click="onPage">
					<Pic :key="peekItem.key" :pic="peekItem.pic" :name="peekItem.name" :problem="peekItem.problem" sharp reach @page="(doc: Document | null) => (page = doc)" />
				</div>
				<Scrolls :key="peekItem.key" ref="scrolls" :page="page" :scale="scale" :glows="glows" :beat="beat" @page="onPage" @next="(key: string) => go(() => peekTo(key))" />
				<Live v-if="peekItem.live && !narrow && !closing" :key="`${peekItem.key} live`" :path="peekItem.live" :name="peekItem.name" :scale="scale" :copied="!!copyAt(peekItem.pic)" :page="page" @ready="liveKey = peekItem.key" @close="close" />
				<!-- The part the tile was about, for a moment: from there the eye takes in the rest of the page. -->
				<div v-if="outline" :key="`${peekItem.key} part`" class="peek-part pointer-events-none absolute z-[1] rounded-[8px] border-2 border-outline-blue-6" :style="outline" aria-hidden="true" />
			</template>
		</div>

		<template v-if="!narrow">
			<button type="button" :class="[ROUND, surface]" :style="{ left: `${box.x - 52}px`, top: `${box.y + box.h / 2 - 20}px` }" aria-label="Previous" :disabled="!peekBefore" @click="go(() => peekGo(-1))">
				<span class="lucide-chevron-left size-5 text-ink-gray-7" aria-hidden="true" />
			</button>
			<button type="button" :class="[ROUND, surface]" :style="{ left: `${box.x + box.w + 12}px`, top: `${box.y + box.h / 2 - 20}px` }" aria-label="Next" :disabled="!peekNext" @click="go(() => peekGo(1))">
				<span class="lucide-chevron-right size-5 text-ink-gray-7" aria-hidden="true" />
			</button>
		</template>

		<!-- One pill under the page: what it is, where it is in the run, and what to do with it. -->
		<div
			v-if="peekItem"
			class="absolute left-1/2 flex h-9 max-w-[calc(100%-24px)] -translate-x-1/2 items-center gap-2 pl-3 pr-1"
			:class="bar"
			:style="{ top: `${box.y + box.h + 12}px` }"
			role="toolbar"
			aria-label="Preview"
		>
			<template v-if="narrow">
				<Button variant="ghost" icon="lucide-chevron-left" aria-label="Previous" class="-ml-2 shrink-0" :disabled="!peekBefore" @click="go(() => peekGo(-1))" />
				<Button variant="ghost" icon="lucide-chevron-right" aria-label="Next" class="-ml-1 shrink-0" :disabled="!peekNext" @click="go(() => peekGo(1))" />
			</template>
			<ProblemMark v-if="peekItem.problem" :problem="peekItem.problem" />
			<span class="min-w-0 max-w-[22rem] truncate text-base-medium text-ink-gray-8" :title="peekItem.name">{{ peekItem.name }}</span>
			<!-- The name of a step has its number. -->
			<span v-if="state.view !== 'flows'" class="shrink-0 whitespace-nowrap text-base tabular-nums text-ink-gray-5">{{ peekIndex + 1 }} / {{ peekItems.length }}</span>
			<Tooltip v-if="liveKey === peekItem.key" text="This is the real page. Click around in it.">
				<Badge class="shrink-0" theme="green" variant="subtle" label="Live" />
			</Tooltip>
			<Button class="shrink-0" variant="subtle" label="Open" @click="openPrototype(peekItem.key)" />
			<Tooltip text="Close">
				<Button class="shrink-0" variant="ghost" icon="lucide-x" aria-label="Close" @click="close" />
			</Tooltip>
		</div>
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
