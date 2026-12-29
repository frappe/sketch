<script setup lang="ts">
// Two options of a set side by side over the canvas, as large as they fit: the one picked first on the left. Each has a bar
// of its own to change it, and the arrow keys change the side that was used last (its bar has a darker edge). What one page
// scrolls the other scrolls too. A set that is a part of the page is compared as that part, as on its tiles. In a narrow window there is one page and a switch, at the same place, so what is different
// jumps out.
import { computed, onBeforeUnmount, onMounted, ref, shallowReactive, watch } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { Badge, Button, TabButtons, Tooltip } from 'frappe-ui'
import { bringTile } from './camera'
import { tileEl } from './keys'
import { PAGE } from './layout'
import { bar, canvasColours } from './look'
import { optionAt, pictureOf, shownOf } from './model'
import { busyTile } from './actions'
import { canMakeDefault, setDefault } from './options'
import { picUrl } from './recording'
import { narrow, selectTile, state } from './store'
import Pic from './Pic.vue'
import Scrolls from './Scrolls.vue'

type Side = 'a' | 'b'
const root = ref<HTMLElement>()
// The one used last; in a narrow window, the one that shows.
const side = ref<Side>('b')
const keyOf = (s: Side) => state.compare?.[s] ?? ''
const set = computed(() => optionAt(keyOf('b'))?.set)
const keys = computed(() => set.value?.options.map((o) => o.pic) ?? [])
const nameOf = (key: string) => optionAt(key)?.option.label ?? ''

// ---- How large
const { width, height } = useWindowSize()
const [BOTTOM, GAP] = [72, 24]
const part = computed(() => !!set.value?.isPart)
const partOf = (key: string) => (part.value ? shownOf(set.value!, optionAt(key)!.option) : undefined)
// Room for the largest option of the set: each stands at the top of that, in the middle, and all at one scale, so the one side
// and the bars stay where they are when the other side steps on.
const full = computed(() => {
	const all = keys.value.map((key) => partOf(key) ?? PAGE)
	return { w: Math.max(...all.map((p) => p.w)), h: Math.max(...all.map((p) => p.h)) }
})
// The bar under a small part is wider than the part.
const LEAST = 240
const top = computed(() => (narrow.value ? 112 : 64))
const edge = computed(() => (narrow.value ? 16 : 40))
const scale = computed(() => {
	const w = narrow.value ? width.value - edge.value * 2 : (width.value - edge.value * 2 - GAP) / 2
	// The pictures are twice the page's size, so a small part can be shown larger than it is.
	return Math.min(part.value ? 1.75 : 1, w / full.value.w, (height.value - top.value - BOTTOM) / full.value.h)
})
const size = computed(() => ({ w: full.value.w * scale.value, h: full.value.h * scale.value }))
const pages = computed(() => {
	const { w, h } = size.value
	const y = top.value + (height.value - top.value - BOTTOM - h) / 2
	const apart = Math.max(w, LEAST) + GAP
	const x = (width.value - w - apart) / 2
	const page = (s: Side, left: number) => {
		const key = keyOf(s)
		const { option } = optionAt(key) ?? {}
		const own = option && partOf(key)
		const px = (n: number) => `${n * scale.value}px`
		const inFrom = (w - (own ?? PAGE).w * scale.value) / 2
		return {
			side: s,
			key,
			x: left + inFrom,
			y,
			middle: left + w / 2,
			nameW: Math.max(w, LEAST) - inFrom,
			part: own,
			sheet: own && option.part ? pictureOf(set.value!, option) : undefined,
			// A card has its own corners, edge and shadow.
			card: !!option?.card && !!picUrl(key, 's'),
			box: { width: px((own ?? PAGE).w), height: px((own ?? PAGE).h), borderRadius: option?.card?.map(px).join(' ') },
		}
	}
	return narrow.value ? [page(side.value, (width.value - w) / 2)] : [page('a', x), page('b', x + apart)]
})

// The option before or after the one on this side, stepping over the one that is on the other side already.
function next(on: Side, by: 1 | -1) {
	let i = keys.value.indexOf(keyOf(on)) + by
	if (keys.value[i] === keyOf(on === 'a' ? 'b' : 'a')) i += by
	return keys.value[i]
}
function go(on: Side, by: 1 | -1) {
	const to = next(on, by)
	side.value = on
	if (to && state.compare) state.compare = { ...state.compare, [on]: to }
}
function close() {
	const key = keyOf(side.value)
	state.compare = null
	selectTile(optionAt(key) ? key : null)
	if (state.selected) bringTile(state.selected)
}
// One of the two can go with a newer recording.
watch(
	() => !!optionAt(keyOf('a')) && !!optionAt(keyOf('b')),
	(both) => both || close(),
)

// ---- The keys: Esc closes, the arrows step, Tab stays in here, and no other key reaches the canvas behind.
const scrolls = ref<InstanceType<typeof Scrolls>[]>([])
const drawn = shallowReactive<Record<Side, HTMLElement | null>>({ a: null, b: null })
function onWheel(e: WheelEvent) {
	e.preventDefault()
	if (e.ctrlKey || part.value) return
	const by = e.deltaY * (e.deltaMode === 1 ? 16 : 1)
	const r = root.value!.querySelector('[data-compare-page]')!.getBoundingClientRect()
	// The same place on both pages.
	const x = r.left + ((e.clientX - pages.value[0].x) % (size.value.w + GAP))
	pages.value.forEach((_, i) => scrolls.value[i]?.scrollBy(by, { x: x + i * (size.value.w + GAP), y: e.clientY }))
}
const scroll = (by: number) => scrolls.value.forEach((s) => s?.scrollBy(by))
const page = () => scrolls.value[0]?.page() ?? 0
function onTab(back: boolean) {
	const all = [...root.value!.querySelectorAll<HTMLElement>('button:not([disabled])')]
	const at = all.indexOf(document.activeElement as HTMLElement)
	all[at < 0 ? (back ? all.length - 1 : 0) : (at + (back ? -1 : 1) + all.length) % all.length].focus()
}
const KEYS: Record<string, (e: KeyboardEvent) => void> = {
	Escape: close,
	ArrowLeft: () => go(side.value, -1),
	ArrowRight: () => go(side.value, 1),
	ArrowDown: () => scroll(60),
	ArrowUp: () => scroll(-60),
	PageDown: () => scroll(page()),
	PageUp: () => scroll(-page()),
	Tab: (e) => onTab(e.shiftKey),
}
function onKey(e: KeyboardEvent) {
	e.stopPropagation()
	if (!KEYS[e.key]) return
	e.preventDefault()
	KEYS[e.key](e)
}
const others: Element[] = []
onMounted(() => {
	for (const el of root.value!.parentElement!.children) if (el !== root.value && !el.hasAttribute('inert')) others.push(el)
	others.forEach((el) => el.setAttribute('inert', ''))
	window.addEventListener('keydown', onKey, true)
	root.value!.focus({ preventScroll: true })
})
onBeforeUnmount(() => {
	window.removeEventListener('keydown', onKey, true)
	others.forEach((el) => el.removeAttribute('inert'))
	if (state.selected) tileEl(state.selected)?.focus({ preventScroll: true })
})
</script>

<template>
	<div
		ref="root"
		role="dialog"
		aria-modal="true"
		:aria-label="set ? `Compare options of ${set.name}` : 'Compare'"
		tabindex="-1"
		class="fixed inset-0 z-[70] outline-none"
		:style="canvasColours"
		@wheel="onWheel"
	>
		<div class="compare-shade absolute inset-0 bg-black/40 backdrop-blur-[6px]" @click="close" />

		<template v-for="p in pages" :key="p.side">
			<div v-if="!narrow" class="absolute flex h-7 items-center gap-2 px-2.5" :class="bar" :style="{ left: `${p.x}px`, top: `${p.y - 36}px`, maxWidth: `${p.nameW}px` }">
				<span class="min-w-0 truncate text-base-medium text-ink-gray-9" :title="nameOf(p.key)">{{ nameOf(p.key) }}</span>
				<Badge v-if="optionAt(p.key)?.option.isDefault" class="shrink-0" variant="subtle" size="sm" label="Default" />
			</div>
			<div
				data-compare-page
				class="absolute"
				:class="p.card ? '' : 'overflow-hidden rounded-[10px] bg-surface-base shadow-2xl ring-1 ring-outline-gray-2'"
				:style="{ left: `${p.x}px`, top: `${p.y}px`, ...p.box }"
				@pointerdown.capture="side = p.side"
			>
				<Pic :pic="p.key" :name="nameOf(p.key)" :problem="picUrl(p.key, 's') ? '' : optionAt(p.key)?.option.why" :part="p.part" :sheet="p.sheet" :card="p.card" sharp :reach="!part" @page="(page: HTMLElement | null) => (drawn[p.side] = page)" />
				<Scrolls v-if="!part" ref="scrolls" :page="drawn[p.side]" :scale="scale" :glows="[]" :beat="0" />
			</div>

			<!-- Under each page: which one it is, and what to do with it. A set of two has nothing to step through. -->
			<div
				v-if="keys.length > 2 || canMakeDefault(p.key) || narrow"
				class="absolute flex -translate-x-1/2 items-center gap-1 p-1"
				:class="[bar, !narrow && side === p.side && keys.length > 2 ? '!border-outline-gray-5' : '']"
				:style="{ left: `${p.middle}px`, top: `${p.y + size.h + 12}px` }"
				role="toolbar"
				:aria-label="`${narrow ? '' : p.side === 'a' ? 'Left: ' : 'Right: '}${nameOf(p.key)}`"
				@pointerdown.capture="side = p.side"
				@focusin="side = p.side"
			>
				<template v-if="keys.length > 2">
					<Button variant="ghost" icon="lucide-chevron-left" aria-label="Previous option" :disabled="!next(p.side, -1)" @click="go(p.side, -1)" />
					<span class="shrink-0 whitespace-nowrap text-center text-base tabular-nums text-ink-gray-5" :style="{ minWidth: `${String(keys.length).length * 2 + 3}ch` }">{{ keys.indexOf(p.key) + 1 }} / {{ keys.length }}</span>
					<Button variant="ghost" icon="lucide-chevron-right" aria-label="Next option" :disabled="!next(p.side, 1)" @click="go(p.side, 1)" />
				</template>
				<Button v-if="canMakeDefault(p.key)" :class="keys.length > 2 ? 'ml-1' : ''" variant="subtle" label="Make default" :loading="busyTile === p.key" @click="setDefault(p.key)" />
				<span v-else-if="narrow && optionAt(p.key)?.option.isDefault" class="px-2 text-base text-ink-gray-6">Default</span>
			</div>
		</template>

		<div v-if="narrow" class="absolute left-1/2 flex max-w-[calc(100%-32px)] -translate-x-1/2 p-1" :class="bar" :style="{ top: `${pages[0].y - 48}px` }">
			<TabButtons v-model="side" :options="[{ label: nameOf(keyOf('a')), value: 'a' }, { label: nameOf(keyOf('b')), value: 'b' }]" />
		</div>

		<div class="absolute right-4 top-4 flex p-1" :class="bar">
			<Tooltip text="Close" side="bottom"><Button variant="ghost" icon="lucide-x" aria-label="Close" @click="close" /></Tooltip>
		</div>
	</div>
</template>

<style scoped>
.compare-shade {
	animation: compare-shade 150ms ease-out;
}
@keyframes compare-shade {
	from {
		opacity: 0;
	}
}
</style>
