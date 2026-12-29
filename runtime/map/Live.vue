<script setup lang="ts">
// The prototype itself on the enlarged page, over its picture: the picture is there at once, and the page takes its place
// when it is ready, so it can be used. The frame is the viewer's own (Shell.vue): sandboxed, in an opaque origin, with
// nothing in it that can act as anyone.
// It looks like the copy it takes the place of, so nothing moves or changes colour: what scrolls is where the copy is, and it
// has the copy's theme, whatever the prototype sets for itself on the way. A page that does not say so stays out of sight.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { placesOf } from '../shared/places'
import { envelope, fromFrame, read, type FromFrame, type Theme, type ToFrame } from '../shared/protocol'
import { boot } from './boot'
import { PAGE } from './layout'
import { pageTheme } from './recording'

// `copied`: there is a copy of this page, and `page` is that once it is drawn.
const props = defineProps<{ path: string; name: string; scale: number; copied: boolean; page: Document | null }>()
const emit = defineEmits<{ ready: []; close: [] }>()

// Once the page is in place, and only when the person stays on it: the arrows can go through many.
const WAIT_MS = 300
// What the page draws after it is ready: its first data, a lazy part.
const SETTLE_MS = 350
// Not in the middle of a scroll.
const STILL_MS = 150
// As long as it takes to appear.
const FADE_MS = 150
// A copy that is not there by then is not coming.
const COPY_MS = 8000
const src = ref('')
const ready = ref(false)
const frame = ref<HTMLIFrameElement>()
const timers: ReturnType<typeof setTimeout>[] = []
const later = (ms: number, act: () => void) => void timers.push(setTimeout(act, ms))

const post = <K extends keyof ToFrame>(type: K, data: ToFrame[K]) => frame.value?.contentWindow?.postMessage(envelope<ToFrame, K>(type, data), '*')

// ---- The theme
// Many a prototype sets one of its own when it starts, some of them late. The one of the canvas is put back each time, until
// the page is there: from then on it is the person's to switch, on that page alone, and nothing of it is saved.
const MOST_TURNS = 20
let painted: Theme | '' = ''
let turnedAt = 0
let turns = 0
let free = false
function putBack() {
	if (painted !== pageTheme() && turns++ < MOST_TURNS) post('theme:set', { theme: pageTheme() })
}
const inTheme = () => painted === pageTheme() && Date.now() - turnedAt > SETTLE_MS

// ---- The place
let begun = false
let placed: (() => void) | null = null
const sleep = (ms: number) => new Promise<void>((done) => later(ms, done))
async function takeOver() {
	for (const until = Date.now() + COPY_MS; ; ) {
		const { page } = props
		const places = page ? placesOf(page.getElementById('copy')!) : () => []
		const was = places()
		const same = () => props.page === page && inTheme() && JSON.stringify(places()) === JSON.stringify(was)
		await sleep(STILL_MS)
		if (props.copied && !props.page && Date.now() < until) continue
		if (!inTheme()) putBack()
		if (!same()) continue
		await new Promise<void>((done) => ((placed = done), post('scroll:set', { places: was })))
		if (same()) break
	}
	ready.value = true
	emit('ready')
	later(FADE_MS, () => (free = true))
}

function onMessage(e: MessageEvent) {
	if (!frame.value || e.source !== frame.value.contentWindow || e.origin !== 'null') return
	const msg = read<FromFrame>(e.data, fromFrame)
	// A page that cannot open leaves its picture.
	if (msg?.type === 'ready' && (msg.data as FromFrame['ready']).status === 'ok' && !begun) {
		begun = true
		later(SETTLE_MS, takeOver)
	}
	if (msg?.type === 'scroll:done') placed?.()
	if (msg?.type === 'theme' && !free) {
		painted = (msg.data as FromFrame['theme']).theme
		turnedAt = Date.now()
		putBack()
	}
	// Escape closes what is open in the page first.
	if (msg?.type === 'key') {
		const { key, layer } = msg.data as FromFrame['key']
		if (key === 'Escape' && !layer) emit('close')
	}
}
onMounted(() => {
	window.addEventListener('message', onMessage)
	later(WAIT_MS, () => (src.value = `/u/${encodeURIComponent(boot.owner_username)}/${encodeURIComponent(boot.slug)}?frame=1&theme=${pageTheme()}#${props.path}`))
})
onBeforeUnmount(() => {
	window.removeEventListener('message', onMessage)
	timers.forEach(clearTimeout)
})
</script>

<template>
	<!-- allow-same-origin must never join these (Shell.vue). -->
	<iframe
		v-if="src"
		ref="frame"
		:src="src"
		:title="name"
		sandbox="allow-scripts allow-forms allow-popups"
		allow="clipboard-write"
		class="absolute left-0 top-0 origin-top-left border-0 bg-surface-base transition-opacity duration-150 motion-reduce:transition-none"
		:class="ready ? 'z-[1]' : 'pointer-events-none opacity-0'"
		:style="{ width: `${PAGE.w}px`, height: `${PAGE.h}px`, transform: `scale(${scale})` }"
		:tabindex="ready ? undefined : -1"
	/>
</template>
