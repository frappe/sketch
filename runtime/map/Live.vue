<script setup lang="ts">
// The prototype itself on the enlarged page, over its picture: the picture is there at once, and the page takes its place
// when it is ready, so it can be used. The frame is the viewer's own (Shell.vue): sandboxed, in an opaque origin, with
// nothing in it that can act as anyone.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { fromFrame, read, type FromFrame } from '../shared/protocol'
import { boot } from './boot'
import { PAGE } from './layout'
import { shown } from '../shell/theme'

const props = defineProps<{ path: string; name: string; scale: number }>()
const emit = defineEmits<{ ready: []; close: [] }>()

// Once the page is in place, and only when the person stays on it: the arrows can go through many.
const WAIT_MS = 300
// What the page draws after it is ready: its first data, a lazy part.
const SETTLE_MS = 350
const src = ref('')
const ready = ref(false)
const frame = ref<HTMLIFrameElement>()
const timers: ReturnType<typeof setTimeout>[] = []
const later = (ms: number, act: () => void) => void timers.push(setTimeout(act, ms))

function onMessage(e: MessageEvent) {
	if (!frame.value || e.source !== frame.value.contentWindow || e.origin !== 'null') return
	const msg = read<FromFrame>(e.data, fromFrame)
	// A page that cannot open leaves its picture.
	if (msg?.type === 'ready' && (msg.data as FromFrame['ready']).status === 'ok')
		later(SETTLE_MS, () => {
			ready.value = true
			emit('ready')
		})
	// Escape closes what is open in the page first.
	if (msg?.type === 'key') {
		const { key, layer } = msg.data as FromFrame['key']
		if (key === 'Escape' && !layer) emit('close')
	}
}
onMounted(() => {
	window.addEventListener('message', onMessage)
	later(WAIT_MS, () => (src.value = `/u/${encodeURIComponent(boot.owner_username)}/${encodeURIComponent(boot.slug)}?frame=1&theme=${shown.value}#${props.path}`))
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
		:class="ready ? '' : 'pointer-events-none opacity-0'"
		:style="{ width: `${PAGE.w}px`, height: `${PAGE.h}px`, transform: `scale(${scale})` }"
		:tabindex="ready ? undefined : -1"
	/>
</template>
