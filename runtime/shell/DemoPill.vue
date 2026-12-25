<script setup lang="ts">
// The Viewer's one floating pill, drawn by the shell over the frame: [annotate button | device toggle | theme toggle | Map | Demo]. The
// annotate button opens the Note, Tweak and Comment bar (Toolbar.vue), which stays its own bar. The device and
// theme toggles are one icon button each, there for everyone. So is Map, a link to the page with every screen and flow
// (runtime/map), which opens on the screen shown here. Demo, only when the page has demo states, opens a card with the app-wide states (Role),
// this page's states and this page's Variants sets, one row each, as the frame reports them (demo.ts): a name and its
// picker. Make default and Keep only this live on the canvas tile's ⋯ only (TileMenu.vue).
// The pill rests at 60% opacity until it is hovered, focused, dragged or a menu is open. It drags by its background
// and snaps to a corner, as the annotate bar does.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { createReusableTemplate, onClickOutside, useElementBounding, useEventListener } from '@vueuse/core'
import { Button, Divider, Dropdown, Tooltip, providePortalTarget } from 'frappe-ui'
import type { ModelSet, ModelState, Rect } from '../shared/protocol'
import { badges, freshIn, hasUnreadThreads, lookAt, pageHasNew } from './badges'
import { choose, demo, measure } from './demo'
import { onFrame, page, post } from './frame'
import LensMenu from './LensMenu.vue'
import { canvas, showView } from './canvas'
import { menuBind } from '../shared/menus'
import { active, enabled, mode, setEnabled } from './annotate'
import { tweakCount } from './tweaks'
import { KEYS, createKeyTips } from './keyTips'
import Keycap from './Keycap.vue'
import { CORNERS, INSET, localAnchor, useCorner, type Corner } from './corner'
import { DIVIDER, TOOLBAR, float } from './floating'
import { WIDE, chrome, phone, screenClip, setView, view } from './view'
import { pickTheme, shown as themeShown, urlTheme } from './theme'

// `annotate`: the pill carries the annotate button (a signed-in person on a Prototype with a toolbar). `noter`: it is
// the owner's, or an invited editor's own, Note; a reader's button is Comment.
const props = defineProps<{ annotate: boolean; noter: boolean }>()

type Row = ModelSet | ModelState

const [DefineRow, RowOf] = createReusableTemplate<{ s: Row }>({
	inheritAttrs: false,
	props: { s: { type: Object, required: true } },
})

const isState = (s: Row): s is ModelState => !('key' in s)
// The row's icon, in the label's ink. A state the frame did not type (an older runtime) is a plain state.
const iconOf = (s: Row) => (!isState(s) ? 'lucide-layers' : s.kind === 'role' ? 'lucide-user-round' : 'lucide-toggle-right')
const setRows = computed(() => demo.sets)
const appRows = computed(() => demo.states.filter((s) => s.path === ''))
const pageStateRows = computed(() => demo.states.filter((s) => s.path !== ''))
const count = computed(() => appRows.value.length + pageStateRows.value.length + setRows.value.length)

// What is new for this person on this page: options teammates made that nobody here has looked at. Unread threads mark
// the annotate button instead.
const optionsOf = (s: ModelSet) => s.options.map((o) => o.value)
const freshOf = (s: Row) => (isState(s) ? 0 : freshIn(optionsOf(s)))
const dot = computed(() => pageHasNew(page.path, setRows.value.flatMap(optionsOf)))
const unread = computed(() => hasUnreadThreads(page.path))

const open = ref(false)
const el = ref<HTMLElement | null>(null)
const pill = ref<HTMLElement | null>(null)
// The pill sat in the page, so a press on it was a press outside the page's open menu or popover: it closes, as before.
// A menu hands the focus back to its trigger in the page, which is no press outside the card it opens: the card keeps
// it.
let pressedAt = 0
function pressed() {
	pressedAt = performance.now()
	post('outside', {})
}
// A page dialog's backdrop covered the pill: it shows through the same tint, and a press on it is a press on the
// backdrop, which is outside the card too. Only where the pill is over the page: a phone's frame keeps the page apart.
const covered = computed(() => !!page.backdrop && !phone.value)
function onBackdrop() {
	close()
	post('outside', {})
}
// The dialog's panel, or a menu over it, hid the pill where it met it: the pill is not drawn then.
const pillBox = useElementBounding(pill)
const meets = (r: Rect) => r.x < pillBox.right.value && r.x + r.w > pillBox.left.value && r.y < pillBox.bottom.value && r.y + r.h > pillBox.top.value
const pillUnder = computed(() => covered.value && pillBox.width.value > 0 && page.layers.some(meets))
const focusCard = () => document.querySelector<HTMLElement>('#sketch-demo-card button')?.focus()
const toggle = () => {
	open.value = !open.value
	if (open.value) {
		// Opening the card is looking at the page's news: the dot clears. The rows keep theirs until opened.
		badges.opened[page.path] = true
		// The rows in page order, as the sets sit now.
		measure()
		// Tab then runs down the rows from the first dropdown.
		nextTick(focusCard)
	}
}
watch(count, (n) => !n && (open.value = false))
watch(() => page.path, () => (open.value = false))
const close = (refocus = false) => {
	if (!open.value) return
	open.value = false
	if (refocus) demoButton.value?.querySelector('button')?.focus()
}
const demoButton = ref<HTMLElement | null>(null)
// An open menu takes the Esc first: one of ours here, or the page's own (the frame says a layer was open).
useEventListener(document, 'keydown', (e: KeyboardEvent) => {
	if (e.key !== 'Escape' || !open.value || document.querySelector('[role="menu"]')) return
	close(true)
})
onBeforeUnmount(onFrame('key', (k) => k.key === 'Escape' && !k.layer && !document.querySelector('[role="menu"]') && close()))

// A menu opened from a row is portalled out of the card; picking from it must not close the card. A press in the page
// (the frame) is outside too.
const stack = ref<HTMLElement | null>(null)
onClickOutside(stack, (e) => (e.type === 'blur' && performance.now() - pressedAt < 500 ? focusCard() : close()), { ignore: ['[role="menu"]'], detectIframe: true })

// ---- Where the pill sits ------------------------------------------------------------------
// The page's own bottom bar (a phone's MobileNav, which the frame measures) holds the bottom corners up. Nothing else
// moves the pill: the annotate bar finds its place beside or above it (Toolbar.vue).
const navLift = (c: Corner) => (c.startsWith('bottom') && !phone.value ? page.navBottom : 0)
// Where it rests at a corner, held up by the page's bottom bar.
function place(c: Corner, avoid: boolean) {
	const [v, hz] = c.split('-')
	const left = hz === 'left' ? INSET : vw.value - pillW.value - INSET
	const top = v === 'top' ? INSET : vh.value - pillH.value - INSET - (avoid ? navLift(c) : 0)
	return { left: Math.max(0, left), top: Math.max(0, top) }
}
const { anchor, style, dragging, ready, rest, slide, pos, width: pillW, height: pillH, vw, vh, bind } = useCorner(
	el,
	CORNERS,
	localAnchor<Corner>('sketch:pill-corner', CORNERS, 'bottom-right'),
	place,
)
// Anything that moves the resting place slides there, except the first paint.
watch(
	() => [rest.value.left, rest.value.top],
	() => ready.value && !dragging.value && slide(),
)
// The annotate bar sits beside or above the pill: it reads where the pill rests from here.
watch(
	[rest, pillW, pillH, anchor],
	() => (chrome.pill = pillH.value > 0 ? { left: rest.value.left, top: rest.value.top, right: rest.value.left + pillW.value, bottom: rest.value.top + pillH.value, corner: anchor.value } : null),
	{ immediate: true },
)
onBeforeUnmount(() => (chrome.pill = null))
const vertical = computed(() => anchor.value.split('-')[0])
const horizontal = computed(() => anchor.value.split('-')[1])
watch(dragging, (d) => d && (open.value = false))

// The toolbar's trigger and the toasts stand above the pill in the bottom-right corner: its height plus what holds it up.
const shown = computed(() => !canvas.open)
watch(
	[pos, pillH, pillW, anchor, shown],
	() => {
		const on = shown.value && anchor.value === 'bottom-right' && pillH.value > 0
		demo.stackH = on ? Math.max(0, window.innerHeight - pos.value.top - INSET) : 0
		demo.pillW = on ? pillW.value : 0
		if (demo.stackH) document.documentElement.style.setProperty('--sketch-variants-h', `${demo.stackH}px`)
		else document.documentElement.style.removeProperty('--sketch-variants-h')
	},
	{ immediate: true },
)
onBeforeUnmount(() => {
	document.documentElement.style.removeProperty('--sketch-variants-h')
	demo.stackH = demo.pillW = 0
})

// ---- The annotate button -----------------------------------------------------------------
const toggleAnnotate = () => {
	if (enabled.value) return setEnabled(false)
	setEnabled(true)
	mode.value = props.noter ? 'note' : 'comment'
	active.value = true
}
// The button is labelled, and the whole pill stays at full opacity, until the bar has been opened once on this browser
// (keyTips.ts). It keeps that shape while the bar is open, so it doesn't shrink while it is in use.
const keyTips = createKeyTips()
const labelled = ref(!keyTips.opened())
watch(enabled, (on) => {
	// Only a bar the person opens counts: the canvas opens it on its own.
	if (on && props.annotate && !canvas.open) keyTips.markOpened()
	else if (!on && keyTips.opened()) labelled.value = false
})
const annotateIcon = computed(() => (props.noter ? 'lucide-mouse-pointer-click' : 'lucide-message-circle'))
const annotateName = computed(() => (props.noter ? 'Annotate' : 'Comment'))
const annotateTip = computed(() =>
	tweakCount.value ? `Annotate (N), ${tweakCount.value} ${tweakCount.value === 1 ? 'tweak' : 'tweaks'} applied` : props.noter ? 'Annotate (N)' : 'Comment (C)',
)
// A press on the pill keeps the focus where it was (in the page, say), so a page menu or popover that is open stays open
// and the tool keys still reach the frame.
const keepFocus = (e: MouseEvent) => e.preventDefault()

// ---- Desktop / Phone ---------------------------------------------------------------------
// A window under 640px is a phone already, so there is nothing to switch.
const showSwitch = computed(() => vw.value >= WIDE)
const narrow = computed(() => vw.value < WIDE)
// One button: its icon is the mode now, a click switches, and the tooltip names the click.
const inPhone = computed(() => view.device !== 'desktop')
const switchDevice = () => setView(inPhone.value ? 'desktop' : view.lastPhone)

// ---- Light / Dark ------------------------------------------------------------------------
// The icon is the theme shown now (a "system" preference included); a click picks the other one explicitly. The same
// path as the Prototype's own switch (theme.ts), saved for a reader on their account and for a guest for the visit.
const dark = computed(() => themeShown.value === 'dark')
// The map opens on this page, in the theme this link fixes. Picking a theme takes it out of the link (theme.ts).
const mapUrl = () => `?map=1${urlTheme() ? `&theme=${urlTheme()}` : ''}#${page.fullPath}`
const switchTheme = () => pickTheme(dark.value ? 'light' : 'dark')

const hasDemo = computed(() => count.value > 0)
const full = computed(() => dragging.value || open.value || enabled.value || (props.annotate && labelled.value))

// Hovering a Variants row outlines the set on the page, where the frame last measured it.
const hovered = ref<string | null>(null)
const box = computed(() => (hovered.value ? (demo.sets.find((s) => s.id === hovered.value)?.rect ?? null) : null))
function hover(s: ModelSet | null) {
	hovered.value = s ? s.id : null
	if (s) measure()
}
watch([() => page.path, open], () => hover(null))

const labelOf = (s: ModelSet) => s.options.find((o) => o.value === s.value)?.label ?? ''
const menuOf = (s: ModelSet) =>
	s.options.map((o) => ({
		label: o.label,
		selected: o.value === s.value,
		onClick: () => choose(s.id, o.value),
	}))

// Leaving for the canvas: Esc there, and Back, land on the Demo button again.
let opener: HTMLElement | null = null
watch(
	() => canvas.open,
	(on) => {
		if (on || !opener) return
		const target = opener
		opener = null
		nextTick(() => target.isConnected && target.focus())
	},
)
function go(view: string) {
	close()
	opener = demoButton.value?.querySelector('button') ?? null
	showView(view)
}
// The foot of the card: this page's first set, else its states, else the first thing the canvas has.
function openHere() {
	const first = setRows.value.find((s) => s.path !== '')
	go(first ? first.view : pageStateRows.value.length ? `page:${pageStateRows.value[0].path}` : 'auto')
}

// Our tooltips open in a plain host inside ours, so they keep their own z-index.
const portalHost = ref<HTMLElement | null>(null)
providePortalTarget(() => portalHost.value ?? undefined)
</script>

<template>
	<DefineRow v-slot="{ s }">
		<!-- Each row is a subgrid of the card, so labels and controls line up across rows. -->
		<div
			class="col-span-full grid grid-cols-subgrid items-center py-0.5"
			@mouseenter="hover(isState(s) ? null : (s as ModelSet))"
			@mouseleave="hover(null)"
		>
			<span class="flex min-w-0 items-center pl-2 text-p-sm text-ink-gray-5 max-md:max-w-[8.5rem]">
				<!-- What the row is: a person, a Variants set, or another state. One line tall, so it sits on the title's first
				line when the title wraps on a phone. -->
				<span class="mr-1.5 flex h-[1lh] shrink-0 items-center self-start" aria-hidden="true">
					<span class="size-4" :class="iconOf(s)" />
				</span>
				<span class="whitespace-nowrap max-md:whitespace-normal">{{ s.label }}</span>
				<span
					v-if="freshOf(s)"
					class="ml-1.5 size-1.5 shrink-0 rounded-full bg-surface-blue-6"
					role="img"
					:title="`${freshOf(s)} new since you last looked`"
					:aria-label="`${freshOf(s)} new since you last looked`"
				/>
			</span>
			<!-- Pickers fill their column, so every chevron sits on the same right edge. -->
			<div v-if="isState(s)" class="min-w-0"><LensMenu :state="s" :show-name="false" fill /></div>
			<div v-else class="min-w-0">
				<Dropdown v-bind="menuBind(`pill:${s.id}`, () => lookAt((s as ModelSet).key))" :options="menuOf(s as ModelSet)">
					<Button class="w-full [&>span]:w-full" variant="ghost" :aria-label="`${s.label}: ${labelOf(s as ModelSet)}`">
						<span class="flex w-full min-w-0 items-center justify-between gap-1.5">
							<span class="max-w-[16rem] truncate text-p-sm text-ink-gray-8 max-md:max-w-[9rem]" :title="labelOf(s as ModelSet)">{{ labelOf(s as ModelSet) }}</span>
							<span class="lucide-chevron-down size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
						</span>
					</Button>
					<template #item-prefix="{ item }">
						<span class="size-4 shrink-0" :class="item.selected ? 'lucide-check' : ''" aria-hidden="true" />
					</template>
					<template #item-label="{ item }">
						<span class="flex min-w-0 max-w-[20rem] items-center gap-2">
							<span class="truncate" :title="item.label">{{ item.label }}</span>
						</span>
					</template>
				</Dropdown>
			</div>
		</div>
	</DefineRow>

	<div v-if="shown" ref="el" data-sketch-ui="variants" class="pointer-events-none fixed z-50" :style="style">
		<div ref="stack" class="relative">
			<div
				v-if="open"
				id="sketch-demo-card"
				class="pointer-events-auto absolute max-h-[60vh] w-max max-w-[calc(100vw-24px)] overflow-y-auto rounded-[16px] border border-outline-gray-1 p-2 shadow-lg"
				:class="[float, vertical === 'top' ? 'top-full mt-1' : 'bottom-full mb-1', horizontal === 'left' ? 'left-0' : 'right-0']"
			>
				<div class="grid grid-cols-[auto_minmax(0,max-content)] items-center gap-x-2">
					<RowOf v-for="s in appRows" :key="s.id" :s="s" />
					<RowOf v-for="s in pageStateRows" :key="s.id" :s="s" />
					<RowOf v-for="s in setRows" :key="s.id" :s="s" />
				</div>
				<Button v-if="demo.canOpen" class="mt-0.5 w-full !justify-start" variant="ghost" icon-left="lucide-layout-grid" label="Open canvas" @click="openHere" />
			</div>
			<div
				ref="pill"
				data-pill="device"
				role="toolbar"
				aria-label="View"
				class="pointer-events-auto relative !gap-0.5 opacity-60 transition-opacity duration-150 ease-out focus-within:opacity-100 hover:opacity-100"
				:class="[TOOLBAR, full ? '!opacity-100' : '', pillUnder ? 'invisible' : '', dragging ? '!cursor-grabbing' : '']"
				v-bind="bind"
			>
				<Tooltip v-if="annotate" :text="annotateTip" :hover-delay="600">
					<span class="relative z-10 inline-flex">
						<Button
							:variant="enabled ? 'subtle' : 'ghost'"
							v-bind="labelled ? { iconLeft: annotateIcon, label: annotateName } : { icon: annotateIcon }"
							:aria-label="annotateName"
							:aria-pressed="enabled"
							@mousedown="keepFocus"
							@click="toggleAnnotate"
						>
							<!-- Until the bar has been opened once, the button says what it is and which key opens it. -->
							<template v-if="labelled && !narrow" #suffix><Keycap :combo="noter ? KEYS.note : KEYS.comment" /></template>
						</Button>
						<!-- Tweaks stay applied with the bar closed; the dot says the page isn't as built. -->
						<span v-if="tweakCount && !enabled" class="pointer-events-none absolute right-0 size-1.5 rounded-full bg-annotate" :class="unread ? 'bottom-0' : 'top-0'" aria-hidden="true" />
						<!-- Unread comments: the dot on the door to them. -->
						<span v-if="unread && !enabled" class="pointer-events-none absolute right-0 top-0 size-1.5 rounded-full bg-surface-blue-6" role="img" aria-label="Unread comments" />
					</span>
				</Tooltip>

				<template v-if="showSwitch">
					<Divider v-if="annotate" orientation="vertical" flex-item :class="DIVIDER" />
					<Tooltip :text="inPhone ? 'Desktop view' : 'Phone view'" :hover-delay="600">
						<Button variant="ghost" :icon="inPhone ? 'lucide-smartphone' : 'lucide-monitor'" :aria-label="inPhone ? 'Desktop view' : 'Phone view'" @click="switchDevice" />
					</Tooltip>
				</template>

				<Divider v-if="annotate || showSwitch" orientation="vertical" flex-item :class="DIVIDER" />
				<Tooltip :text="dark ? 'Light mode' : 'Dark mode'" :hover-delay="600">
					<Button variant="ghost" :icon="dark ? 'lucide-moon' : 'lucide-sun'" :aria-label="dark ? 'Light mode' : 'Dark mode'" @click="switchTheme" />
				</Tooltip>

				<Divider orientation="vertical" flex-item :class="DIVIDER" />
				<Tooltip text="Map" :hover-delay="600">
					<Button variant="ghost" icon="lucide-map" aria-label="Map" :href="mapUrl()" target="_self" draggable="false" />
				</Tooltip>

				<template v-if="hasDemo">
					<Divider orientation="vertical" flex-item :class="DIVIDER" />
					<div ref="demoButton" class="inline-flex">
						<Button variant="ghost" aria-controls="sketch-demo-card" :aria-expanded="open" :class="open ? '!bg-surface-gray-3' : ''" :inert="covered" @pointerdown="pressed" @click="toggle">
							<span class="flex items-center gap-1.5">
								<span class="text-p-sm text-ink-gray-8">Demo</span>
								<span v-if="dot && !open" class="size-1.5 shrink-0 rounded-full bg-surface-blue-6" role="img" aria-label="New on this page" />
								<span class="size-3.5 text-ink-gray-5" :class="open ? 'lucide-chevron-up' : 'lucide-chevron-down'" aria-hidden="true" />
							</span>
						</Button>
					</div>
				</template>
				<!-- The backdrop's tint over the pill and its ring (the ring is a 1px shadow, so is this). -->
				<div
					v-if="covered"
					class="absolute inset-0 rounded-[inherit]"
					:style="{ backgroundColor: page.backdrop, boxShadow: `0 0 0 1px ${page.backdrop}` }"
					aria-hidden="true"
					@pointerdown="onBackdrop"
				/>
			</div>
		</div>
		<div ref="portalHost" />
	</div>

	<!-- The outline over the hovered set's rect: in Phone view only on the phone's screen (view.ts). -->
	<div class="pointer-events-none z-50" :style="screenClip ?? undefined">
		<div
			v-if="box && hovered && shown"
			data-sketch-ui="variants"
			class="pointer-events-none fixed z-50 rounded-4 border-2 border-outline-blue-6"
			:style="{ left: `${box.x - 4}px`, top: `${box.y - 4}px`, width: `${box.w + 8}px`, height: `${box.h + 8}px` }"
			aria-hidden="true"
		/>
	</div>
</template>
