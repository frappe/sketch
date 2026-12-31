<script setup lang="ts">
// The Viewer shell: Sketch's own page at /u/<username>/<slug> (sketch/viewer.py). The Prototype runs in a
// full-viewport sandboxed iframe of the same URL with ?frame=1, in an opaque origin, holding no credential.
// Everything that acts as the reader, or shows a person's data, is drawn here, on Sketch's origin, over the
// frame, and every write goes over the session (api.ts). The shell never scrolls; the frame's rects are the
// shell's coordinates.
import { computed, markRaw, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useElementBounding, useWindowSize } from '@vueuse/core'
import { createMemoryHistory, createRouter } from 'vue-router'
import { FrappeUIProvider, toast } from 'frappe-ui'
import { replaceAddress } from '../shared/backCloses'
import { fromFrame, read, type FromFrame, type Theme } from '../shared/protocol'
import { host, type Role } from './host'
import type { ShellBoot } from './boot'
import { showAddress } from './address'
import { applyTheme, chooseTheme, initTheme, preferenceNow, resolveTheme, urlTheme } from './theme'
import { startLiveReload, type LiveReload } from './liveReload'
import { initActions } from './actions'
import { placeToasts } from './toasts'
import { initApi } from './api'
import { reportAutomated } from '../shared/automated'
import { freshOptions, initBadges } from './badges'
import { frameGone, page, post, receive, retrack, setFrameWindow } from './frame'
import { refreshNotes, restoreNotes, startSaving } from './notes'
import CanvasLayer from './CanvasLayer.vue'
import ConfirmVariantDialog from './ConfirmVariantDialog.vue'
import DemoPill from './DemoPill.vue'
import MovedNotice from './MovedNotice.vue'
import TileMenu from './TileMenu.vue'
import ZoomMenu from './ZoomMenu.vue'
import ShareButton from './ShareButton.vue'
import Toolbar from './Toolbar.vue'
import ViewerNote from './ViewerNote.vue'
import PhoneStage from './PhoneStage.vue'
import { lift, phone, toShell, view } from './view'

const props = defineProps<{ boot: ShellBoot }>()

// The statuses that paint boot.js's status screen instead of the Prototype.
const STATUS_SCREENS = ['empty', 'compile-failed', 'link-failed', 'boot-failed']
// `errors` mounted the Prototype, but a first render that threw leaves the page empty and boot.js paints the screen
// then too. It keeps the toolbar, so it is not in the list above.
const WORDED = [...STATUS_SCREENS, 'errors']

const frame = shallowRef<HTMLIFrameElement | null>(null)
initTheme(props.boot.prototype_theme, !!props.boot.me)
const theme = ref<Theme>(resolveTheme())
applyTheme(theme.value)

// What the frame last said about itself lives in frame.ts `page`: the chrome lays itself out from it.
watch(frame, (el) => setFrameWindow(el?.contentWindow ?? null), { flush: 'sync' })

// ---- Who is reading, for the toolbar -------------------------------------------------------
// Note is the owner's, and an invited editor's own; Comment is anyone signed in who can open the page
// (`me`); a signed-out visitor to a public Prototype gets "Sign in to comment". Nobody else gets a toolbar.
const boot = props.boot
showAddress(boot.address)
reportAutomated(boot.csrf_token)
const noter = boot.role === 'owner' || (boot.role === 'editor' && !!boot.me)
const role: Role = noter ? (boot.role as Role) : boot.me ? 'reader' : 'guest'
const toolbar = noter || !!boot.me || boot.sign_in
const guest = role === 'guest'
if (toolbar) {
	initApi(boot.name, boot.csrf_token)
	Object.assign(host, { name: boot.name, title: (boot.title ?? '').trim(), role, me: boot.me?.username ?? '', openCount: Number(boot.comments_open) || 0 })
	initBadges(boot.badges, !!boot.me)
	if (noter) {
		restoreNotes(boot.annotations, boot.annotations_epoch)
		startSaving()
	}
}
// The toolbar comes once the Prototype has drawn, as it did in the frame, and stays through a live reload.
const shown = ref(false)
// Share is on the owner's own Page, never on a Prototype, whose corners belong to the design.
const shares = boot.role === 'owner' && boot.is_page
// The pill is there for everyone once the Prototype has drawn, and stays through a live reload; nothing on a status screen.
const pillShown = ref(false)
watch(
	() => (page.ready ? !STATUS_SCREENS.includes(page.status) : null),
	(ok) => ok !== null && (pillShown.value = ok),
)
watch(
	() => page.ready && !STATUS_SCREENS.includes(page.status),
	(ok) => {
		if (!ok) return
		shown.value = toolbar
		// The page names, for the comments list's rows (host.ts pageNameOf). Nothing renders from it.
		host.router = createRouter({
			history: createMemoryHistory(),
			routes: page.pages.map((p) => ({ path: p.path, component: { render: () => null }, meta: { title: p.title } })),
		})
	},
)

// The iframe is recreated (a new key) to reload it, so a reload is a fresh load even when the URL is the same.
const generation = ref(0)
const src = ref(frameUrl())

// The iframe boots on the shell's own hash, so a deep link and ?canvas= land where they point. It paints the
// prototype theme itself (theme.ts): a theme the link fixes, else the reader's preference.
function frameUrl() {
	const url = new URL(props.boot.frame_src, location.origin)
	const fixed = urlTheme()
	if (fixed) url.searchParams.set('theme', fixed)
	url.searchParams.set('pref', preferenceNow())
	return url.pathname + url.search + location.hash
}

function reloadFrame() {
	frameStatus = ''
	frameGone()
	src.value = frameUrl()
	generation.value++
}

// ---- Frame -> shell -------------------------------------------------------------------------
const handlers: { [K in keyof FromFrame]?: (d: FromFrame[K]) => void } = {
	ready: ({ status }) => {
		// The options new to this reader, for the "New" badge on their tiles: option values, nothing about anyone.
		const fresh = freshOptions()
		if (fresh.length) post('display', { newOptions: fresh })
		frameStatus = status
		if (WORDED.includes(status)) sendCopy()
	},
	route: ({ fullPath }) => {
		if (!fullPath.startsWith('/')) return
		const hash = `#${fullPath}`
		// replaceState fires no hashchange, so this never echoes back to the frame as a nav.
		if (location.hash !== hash) replaceAddress(location.pathname + location.search + hash)
	},
	theme: ({ theme: next }) => {
		theme.value = next
		applyTheme(next)
	},
	'theme:choose': ({ theme: next }) => chooseTheme(next),
	// layout, demo, hover, pick, drag, rects, track, key, canvas, tile:pick, canvas:click and canvas:revealed go to
	// frame.ts (`receive`), for the toolbar and the canvas layer; model to demo.ts (the Demo pill), tile:menu to
	// TileMenu.vue, zoom:menu to ZoomMenu.vue, tile:rects to canvas.ts, tweak:info and tweak:rects to tweaks.ts and
	// TweakLayer.vue.
}

function onMessage(e: MessageEvent) {
	// Only our own iframe, and only while it is in its opaque origin. Anything else is not the Prototype.
	if (!frame.value || e.source !== frame.value.contentWindow || e.origin !== 'null') return
	const msg = read<FromFrame>(e.data, fromFrame)
	if (!msg) return
	// In Phone view the frame's rects are mapped onto the shell's own coordinates first (view.ts).
	const data = toShell(msg.type, msg.data as never)
	receive(msg.type, data as never)
	;(handlers[msg.type] as ((d: unknown) => void) | undefined)?.(data)
}

// ---- Shell -> frame -------------------------------------------------------------------------
// A hash typed into the address bar moves the page in the frame.
function onHashChange() {
	const path = location.hash.replace(/^#/, '') || '/'
	post('nav', { path })
}

// What the frame's status screen says: who reads it, and whether the agent is still building (sketch/build_state.py).
// The owner's poller keeps `building` current; a visitor keeps the state at load.
let building = !!props.boot.building
let frameStatus = ''
function sendCopy() {
	post('copy', { owner: props.boot.role === 'owner', building })
}
function onBuilding(next: boolean) {
	building = next
	if (WORDED.includes(frameStatus)) sendCopy()
}

// The revision moved: the agent wrote files, or changed the saved notes (their epoch is part of it).
function onRevision() {
	reloadFrame()
	if (noter) void refreshNotes()
}

let live: LiveReload | null = null
// The variant writes (Make default, Keep only this, Delete variant) reload the frame and hold the live reload meanwhile.
initActions({
	name: boot.name,
	slug: boot.slug,
	role: boot.role,
	me: boot.me?.username ?? '',
	reload: reloadFrame,
	hold: async () => (live ? live.hold() : async () => {}),
})
placeToasts()
// Where the frame's screen is on the shell, and how much it is scaled: what maps its rects onto ours (view.ts). It moves
// with the device, the zoom, the window and the backdrop's scroll; the frame is asked to say where everything is again.
const { width: vw, height: vh } = useWindowSize()
const bounds = useElementBounding(frame)
function measureFrame() {
	bounds.update()
	const w = frame.value?.offsetWidth || 1
	Object.assign(
		view,
		phone.value
			? { ox: bounds.left.value, oy: bounds.top.value, w: bounds.width.value, h: bounds.height.value, s: bounds.width.value / w }
			: { ox: 0, oy: 0, w: 0, h: 0, s: 1 },
	)
}
watch([phone, () => view.device, () => view.frame, () => view.zoom, vw, vh], () => nextTick(measureFrame), { flush: 'post' })
watch([bounds.left, bounds.top, bounds.width, bounds.height], measureFrame)
watch(
	() => [view.ox, view.oy, view.s],
	() => retrack(),
	{ flush: 'post' },
)
onMounted(() => {
	window.addEventListener('message', onMessage)
	window.addEventListener('hashchange', onHashChange)
	// Only the owner has an agent writing to the tree, and only the owner's page carries a baseline.
	if (props.boot.role === 'owner' && props.boot.rev)
		live = startLiveReload(props.boot.slug, props.boot.rev, onRevision, building, onBuilding)
	// Only the owner's boot carries `moved`. It stays until they dismiss it (MovedNotice.vue).
	if (boot.moved)
		toast.custom(markRaw(MovedNotice), {
			id: 'sketch-moved',
			duration: Infinity,
			dismissible: false,
			componentProps: { toastId: 'sketch-moved', name: boot.name, slug: boot.slug, ...boot.moved },
		})
})
onBeforeUnmount(() => {
	window.removeEventListener('message', onMessage)
	window.removeEventListener('hashchange', onHashChange)
	live?.stop()
})
</script>

<template>
	<FrappeUIProvider>
		<!-- allow-same-origin must never join these: it hands the frame Sketch's origin and the session. -->
		<PhoneStage @moved="measureFrame">
			<iframe
				:key="generation"
				ref="frame"
				:src="src"
				:title="boot.title"
				sandbox="allow-scripts allow-forms allow-popups"
				allow="clipboard-write"
				class="absolute inset-0 block size-full border-0"
				:style="lift ?? undefined"
			/>
		</PhoneStage>
		<!-- Sketch's chrome over the frame. It takes no pointer events itself; each widget opts back in. -->
		<div data-sketch-ui="shell" class="pointer-events-none fixed inset-0">
			<CanvasLayer />
			<DemoPill v-if="pillShown" :annotate="toolbar && !guest" :noter="noter" />
			<TileMenu />
			<ConfirmVariantDialog />
			<ZoomMenu />
			<Toolbar v-if="shown" :noter="noter" />
			<ViewerNote v-if="pillShown" />
			<ShareButton v-if="shown && shares" :slug="boot.slug" :csrf-token="boot.csrf_token" />
		</div>
	</FrappeUIProvider>
</template>
