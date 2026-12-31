<script setup lang="ts">
// The canvas: the map of the screens, the flow that is picked, the sets of variants or the states. It moves and zooms as one element (camera.ts), and only
// what was selected or hovered is ever drawn again. A selected screen stays at full strength with the screens it leads to and
// the ones above it, and the rest of the map steps back.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AimBox from './AimBox.vue'
import CanvasMenu from './CanvasMenu.vue'
import FlowView from './FlowView.vue'
import Pins from './Pins.vue'
import ScreenTile from './ScreenTile.vue'
import StatesView from './StatesView.vue'
import TileDots from './TileDots.vue'
import VariantsView from './VariantsView.vue'
import { badges, lookAt } from '../shell/badges'
import { askableOn } from './ask'
import { layoutTree } from './branches'
import { enterLayout, mountCanvas, near, openAt, packBox, setViewport, showTile, vSized, zoomToArea } from './camera'
import { clickToCompare } from './compare'
import { layoutFlow } from './flow'
import { hold, useGestures } from './gestures'
import { pageOf, tileEl, useKeys } from './keys'
import { layoutScreen, layoutSet, layoutSets, layoutStates } from './grid'
import { headScale, noLayout, union, type Group } from './layout'
import { dark } from './look'
import { optionAt, stateAreas } from './model'
import { enlarge } from './peek'
import { recording } from './recording'
import { layoutSitemap } from './sitemap'
import { arrivedAt, leadsTo, model, narrow, pickedFlow, pickedSet, pickedStates, selectTile, shownSets, shownStates, state, tileInfo } from './store'
import { clickOutside, placeOn, takeAim } from './talk'

const root = ref<HTMLElement>()
const world = ref<HTMLElement>()
const dots = ref<HTMLElement>()

const map = computed(() => layoutSitemap(model.value.screens, model.value.areas, model.value.home, packBox.value))
const flow = computed(() => (pickedFlow.value ? layoutFlow(pickedFlow.value, pickedFlow.value.shape) : noLayout('flow-none')))
const onMap = computed(() => state.view === 'screens')
const variants = computed(() => {
	const set = pickedSet.value
	if (!set) return layoutSets(shownSets.value, packBox.value)
	// A tree needs more room across than a narrow window has: there each tile says what it came from (OptionTile.vue).
	return (!narrow.value && layoutTree(set, packBox.value)) || layoutSet(set, packBox.value, narrow.value)
})
const states = computed(() => {
	const one = pickedStates.value
	return one ? layoutScreen(one.screen.id, one.lines, packBox.value, narrow.value, askableOn(one.screen.id).length > 0) : layoutStates(shownStates.value, packBox.value, narrow.value)
})
const layout = computed(() => ({ screens: map, flows: flow, variants, states })[state.view].value)

// The selected screen, the ones it leads to, and the ones it hangs under up to the first: where it goes, and where it sits.
const lit = computed(() => {
	if (!onMap.value || !state.selected) return null
	const ids = new Set([state.selected, ...leadsTo(state.selected)])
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

// Where on its page a tile is pointed at.
function spotAt(e: PointerEvent): [string, number, number] | null {
	const key = tileAt(e.target)
	const page = key && pageOf(key)?.getBoundingClientRect()
	if (!page) return null
	const within = (n: number, size: number) => Math.min(1, Math.max(0, n / size))
	return [key, within(e.clientX - page.left, page.width), within(e.clientY - page.top, page.height)]
}

function onClick(e: PointerEvent) {
	const key = tileAt(e.target)
	if (state.tool !== 'select') {
		// A comment or a note goes on the page, on what was clicked.
		const spot = spotAt(e)
		return void (spot ? placeOn(...spot) : clickOutside())
	}
	if (clickOutside() || clickToCompare(key, e.shiftKey || e.metaKey || e.ctrlKey)) return
	const section = !key && e.target instanceof Element && e.target.closest<HTMLElement>('[data-section]')?.dataset.section
	if (section) return zoomToSection(section)
	const area = !key && e.target instanceof Element && e.target.closest<HTMLElement>('[data-area]')?.dataset.area
	const group = area && map.value.groups[Number(area)]
	if (!group) return selectTile(key)
	// The title of an area zooms to it.
	const b = union(group.ids.map((id) => map.value.tiles.get(id)!.cell), 24)
	zoomToArea({ ...b, y: group.rect.y, h: b.y + b.h - 24 - group.rect.y })
}
// And so does the name of an area of States.
function zoomToSection(name: string) {
	const l = layout.value
	const keys = (stateAreas.value.find((a) => a.name === name)?.screens ?? []).flatMap((s) => s.lines).flatMap((line) => line.tiles.map((t) => t.key))
	const bodies = keys.flatMap((key) => l.tiles.get(key)?.body ?? [])
	const head = l.wrap?.heads.find((h) => h.id === name)
	if (!bodies.length || !head) return
	const b = union(bodies, 0)
	const over = 96 / l.wrap!.openK
	zoomToArea({ x: b.x - 24, y: b.y - over, w: Math.max(b.w, head.w) + 48, h: b.h + over + 48 })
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
function onPointer(e: PointerEvent) {
	if (state.tool === 'select' || e.pointerType === 'touch') return
	const spot = panning.value ? null : spotAt(e)
	if (spot) takeAim(...spot)
	else takeAim(null)
}
function onLeave() {
	state.hovered = null
	takeAim(null)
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
// An option that was looked at is not new any more.
watch(
	() => state.view === 'variants' && optionAt(state.selected)?.option.value,
	(option) => option && badges.fresh[option] && (badges.clicked[option] = true),
)
// To open a set is to look at its options.
watch(pickedSet, (set) => set && lookAt(set.key), { immediate: true })
let was = ''
function enter() {
	if (!recording.value) return
	const l = layout.value
	// A newer recording may be without the tile that was selected.
	if (state.selected && !l.tiles.has(state.selected)) selectTile(null)
	if (state.second && !l.tiles.has(state.second)) state.second = null
	if (state.hovered && !tileInfo(state.hovered)) state.hovered = null
	enterLayout(l)
	if (!was) {
		// A link to a tile has it selected. Someone who comes from the prototype's page came to look round from there, so
		// nothing is selected and nothing steps back.
		const { key, linked } = arrivedAt((key) => l.tiles.has(key))
		if (key && linked) {
			selectTile(key)
			showTile(key)
		} else if (key) {
			state.screen = key
			openAt(key, key === model.value.home)
		}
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
		:data-tool="state.tool"
		@pointerdown="onDown"
		@pointerover="onOver"
		@pointermove="onPointer"
		@pointerleave="onLeave"
		@focusin="onFocus"
		@focusout="onBlur"
		@contextmenu.prevent="onContextmenu"
		@dblclick="state.tool === 'select' && enlarge(tileAt($event.target))"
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
						v-if="g.area && g.ids.some((id) => near.has(id))"
						v-sized="heading(g)"
						:data-area="n"
						:data-head-of="g.ids[0]"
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
			<FlowView v-else-if="state.view === 'flows' && flow.flow && pickedFlow" :key="pickedFlow.id" :flow="pickedFlow" :layout="flow" />
			<VariantsView v-else-if="state.view === 'variants' && layout.wrap" :layout="layout" />
			<StatesView v-else-if="state.view === 'states' && layout.wrap" :layout="layout" />
			<TileDots v-if="state.tool === 'select'" />
			<Pins />
		</div>
		<AimBox />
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
[data-tool='comment'] [data-tile-id],
[data-tool='note'] [data-tile-id] {
	cursor: crosshair;
}
</style>
