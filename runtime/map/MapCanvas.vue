<script setup lang="ts">
// The canvas: the map of the screens, or the flow that is picked. It moves and zooms as one element (camera.ts), and only
// what was selected or hovered is ever drawn again. A selected screen stays at full strength with the screens it leads to and
// the ones above it, and the rest of the map steps back.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import CanvasMenu from './CanvasMenu.vue'
import FlowView from './FlowView.vue'
import ScreenTile from './ScreenTile.vue'
import TileDots from './TileDots.vue'
import { enterLayout, mountCanvas, packBox, setViewport, showTile, vSized, zoomToArea } from './camera'
import { layoutFlow } from './flow'
import { hold, useGestures } from './gestures'
import { tileEl, useKeys } from './keys'
import { headScale, noLayout, union, type Group } from './layout'
import { dark } from './look'
import { openPeek } from './peek'
import { recording } from './recording'
import { layoutSitemap } from './sitemap'
import { arrivedAt, connectionsOf, model, pickedFlow, selectTile, state, tileInfo } from './store'

const root = ref<HTMLElement>()
const world = ref<HTMLElement>()
const dots = ref<HTMLElement>()

const map = computed(() => layoutSitemap(model.value.screens, model.value.areas, model.value.home, packBox.value))
const flow = computed(() => (pickedFlow.value ? layoutFlow(pickedFlow.value, pickedFlow.value.shape) : noLayout('flow-none')))
const onMap = computed(() => state.view === 'screens')
const layout = computed(() => (onMap.value ? map.value : flow.value))

// The selected screen, the ones it leads to, and the ones it hangs under up to the first: where it goes, and where it sits.
const lit = computed(() => {
	if (!onMap.value || !state.selected) return null
	const ids = new Set([state.selected, ...connectionsOf(state.selected).leadsTo.map((s) => s.id)])
	const { screens, home } = model.value
	const above = new Set<string>()
	for (let at = screens.get(state.selected)?.parent; at && screens.has(at) && !above.has(at); at = screens.get(at)!.parent) above.add(at)
	if (screens.get(state.selected)?.linked) above.add(home)
	return new Set([...ids, ...above])
})
const litTree = computed(() => (lit.value && map.value.litTree?.(lit.value)) || '')
// In dark the tiles that step back keep a little more, or they are gone.
const opacityOf = (id: string) => (!lit.value || lit.value.has(id) ? 1 : dark.value ? 0.5 : 0.35)
const line = (k: number) => ({ strokeWidth: `${1 / k}px` })
// A heading stands 8px on screen above its first tile at any zoom, and is cut at its own column. With no room for a word
// (40px on screen) it goes.
const heading = (g: Group) => (k: number) => ({
	top: `${map.value.head - 8 / k - 17 * headScale(k)}px`,
	transform: `scale(${headScale(k)})`,
	maxWidth: `${g.w / headScale(k) - 8}px`,
	opacity: String(g.w * k < 40 ? 0 : lit.value && !g.ids.some((id) => lit.value!.has(id)) ? 0.5 : 1),
})

// ---- The pointer
const tileAt = (target: EventTarget | null) => (target instanceof Element ? (target.closest<HTMLElement>('[data-tile-id]')?.dataset.tileId ?? null) : null)
const inTileMenu = (target: EventTarget | null) => target instanceof Element && !!target.closest('[data-tile-menu]')

function onClick(e: PointerEvent) {
	const key = tileAt(e.target)
	const area = !key && e.target instanceof Element && e.target.closest<HTMLElement>('[data-area]')?.dataset.area
	const group = area && map.value.groups[Number(area)]
	if (!group) return selectTile(key)
	// The title of an area zooms to it.
	const b = union(group.ids.map((id) => map.value.tiles.get(id)!.cell), 24)
	zoomToArea({ ...b, y: group.rect.y, h: b.y + b.h - 24 - group.rect.y })
}
let pressedAt = -1e9
function onPress(target: EventTarget | null, x: number, y: number) {
	pressedAt = performance.now()
	openMenu(target, x, y)
}
const { panning, onDown, onWheel, release } = useGestures(root, { click: onClick, press: onPress })
const cursor = computed(() => (panning.value ? 'grabbing' : hold.space ? 'grab' : 'default'))

function onOver(e: PointerEvent) {
	if (!panning.value && !inTileMenu(e.target)) state.hovered = tileAt(e.target)
}
// The keyboard brought a tile into focus: the canvas moves to it.
function onFocus(e: FocusEvent) {
	if (inTileMenu(e.target)) return
	state.focused = (e.target as Element).matches(':focus-visible') ? tileAt(e.target) : null
	if (state.focused) showTile(state.focused)
}
function onBlur(e: FocusEvent) {
	if (!inTileMenu(e.relatedTarget)) state.focused = null
}

// ---- The menu at the pointer
const menu = ref<InstanceType<typeof CanvasMenu>>()
function openMenu(target: EventTarget | null, x: number, y: number) {
	const key = inTileMenu(target) ? (state.hovered ?? state.selected) : tileAt(target)
	// This press is the menu's: it does not go on as a pan, and letting go of it is not a click.
	release()
	if (key) selectTile(key)
	menu.value?.openAt(x, y, key)
}
function onContextmenu(e: MouseEvent) {
	// Some browsers follow a long press with a right click of their own: the menu is open already.
	if (performance.now() - pressedAt > 700) openMenu(e.target, e.clientX, e.clientY)
}
// From the keyboard it opens inside the tile's top left corner.
useKeys((key) => {
	const r = tileEl(key)?.getBoundingClientRect()
	if (!r) return
	selectTile(key)
	menu.value?.openAt(r.left + Math.min(24, r.width / 2), r.top + Math.min(24, r.height / 2), key)
})

// ---- What it shows
let was = ''
function enter() {
	if (!recording.value) return
	const l = layout.value
	// A newer recording may be without the tile that was selected.
	if (state.selected && !l.tiles.has(state.selected)) selectTile(null)
	if (state.hovered && !tileInfo(state.hovered)) state.hovered = null
	enterLayout(l)
	if (!was) {
		// A link to a tile has it selected. Someone who comes from the prototype's page came to see the whole map, so nothing
		// steps back: the canvas only goes to where they were.
		const { key, linked } = arrivedAt((key) => l.tiles.has(key))
		if (linked) selectTile(key)
		else if (key) state.screen = key
		if (key && (linked || key !== model.value.home)) showTile(key)
	} else if (was !== l.key && onMap.value && state.selected) showTile(state.selected, true)
	was = l.key
}
let resized: ResizeObserver
onMounted(() => {
	const el = root.value!
	mountCanvas(world.value!, dots.value!, el.clientWidth, el.clientHeight)
	watch([layout, recording], enter, { immediate: true })
	resized = new ResizeObserver(() => setViewport(el.clientWidth, el.clientHeight))
	resized.observe(el)
})
onBeforeUnmount(() => resized.disconnect())
</script>

<template>
	<div
		ref="root"
		class="absolute inset-0 touch-none select-none"
		style="overflow: clip; background: var(--canvas)"
		:style="{ cursor }"
		@pointerdown="onDown"
		@pointerover="onOver"
		@pointerleave="state.hovered = null"
		@focusin="onFocus"
		@focusout="onBlur"
		@contextmenu.prevent="onContextmenu"
		@dblclick="openPeek(tileAt($event.target))"
		@wheel.prevent="onWheel"
	>
		<div
			ref="dots"
			class="pointer-events-none absolute inset-0 text-ink-gray-3 opacity-40"
			style="background-image: radial-gradient(currentColor 1px, transparent 1px); background-size: 24px 24px"
		/>
		<div ref="world" class="absolute left-0 top-0 origin-top-left">
			<template v-if="onMap">
				<div
					v-for="(g, n) in map.groups"
					:key="n"
					class="absolute"
					:style="{ left: `${g.rect.x}px`, top: `${g.rect.y}px`, width: `${g.rect.w}px`, height: `${g.rect.h}px` }"
				>
					<div
						v-if="g.area"
						v-sized="heading(g)"
						:data-area="n"
						class="absolute left-0 origin-top-left cursor-pointer truncate text-[14px] font-medium leading-tight text-ink-gray-7 transition-opacity duration-150 hover:text-ink-gray-9"
					>
						{{ g.area }}
					</div>
				</div>
				<!-- One path for the whole tree: a path for each line has the browser sort every tile against every line as it pans. -->
				<svg class="pointer-events-none absolute left-0 top-0 overflow-visible" width="1" height="1" fill="none" stroke="currentColor" stroke-linejoin="round" aria-hidden="true">
					<path v-sized="line" class="text-ink-gray-3 transition-opacity duration-150" :d="map.tree" :style="{ opacity: lit ? 0.5 : 1 }" />
					<path v-if="litTree" v-sized="line" class="text-ink-gray-4" :d="litTree" />
				</svg>
				<ScreenTile v-for="[id, at] in map.tiles" :key="id" :screen="model.screens.get(id)!" :at="at" :opacity="opacityOf(id)" />
			</template>
			<FlowView v-else-if="flow.flow && pickedFlow" :key="pickedFlow.id" :flow="pickedFlow" :layout="flow" />
			<TileDots />
		</div>
		<CanvasMenu ref="menu" />
	</div>
</template>

<style>
/* The pages of a flow use none of the sizes the canvas sets on it, so they are not styled again as it zooms. */
.map-still {
	--inv: 1;
	--title: 0px;
	--body: 0px;
	--small: 0px;
	--above: 0px;
	--below: 0px;
	--pitch: 0px;
}
</style>
