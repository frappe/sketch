<script setup lang="ts">
// A prototype's map: every screen and how they hang together, and what people do in it step by step. The canvas fills the
// window, and the rail with its panel, the view controls and the enlarged page float over it.
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { FrappeUIProvider, Spinner } from 'frappe-ui'
import { applyTheme, initTheme, preferenceNow, resolveTheme, urlTheme } from '../shell/theme'
import { initApi } from '../shell/api'
import { boot, canEdit, signedIn } from './boot'
import { linkTo } from './link'
import { canvasColours } from './look'
import { peek } from './peek'
import { recording, retry, retrying, status, unreachable } from './recording'
import { model, pickedFlow, sheetOpen, state } from './store'
import LoadingTiles from './LoadingTiles.vue'
import MapCanvas from './MapCanvas.vue'
import Notice from './Notice.vue'
import Peek from './Peek.vue'
import Side from './Side.vue'
import ViewControls from './ViewControls.vue'

document.title = `${boot.title} · Map`
initApi(boot.name, boot.csrf_token)
initTheme(boot.prototype_theme, signedIn)
applyTheme(resolveTheme())
// Someone whose theme is the system's sees it change with the system.
const system = matchMedia('(prefers-color-scheme: dark)')
const followSystem = () => preferenceNow() === 'system' && !urlTheme() && applyTheme(resolveTheme())

type Said = { title: string; text: string; action?: string; act?: () => void; making?: boolean }
const reload = () => location.reload()
const notice = computed<Said | null>(() => {
	const s = status.value
	if (recording.value) {
		if (!model.value.screens.size) return { title: 'No screens yet', text: canEdit ? 'Ask your agent to build a screen.' : 'This prototype has no screens.' }
		if (state.view === 'flows' && !model.value.flows.length)
			return canEdit ? { title: 'No user flows yet', text: 'Ask your agent to add user flows to this prototype.' } : { title: 'No user flows', text: '' }
		return null
	}
	if (unreachable.value) return { title: 'This map could not be loaded', text: 'Check your connection and try again.', action: 'Try again', act: reload }
	if (s.stamp) return null
	if (s.recording) return { title: 'Making the map', text: 'Sketch is opening every screen and trying the flows. It takes about a minute.', making: true }
	if (s.state === 'failed') return { title: 'This map could not be made', text: s.error, action: canEdit ? 'Try again' : undefined, act: retry }
	return { title: 'The map could not be started', text: 'Too many maps are being made right now. Try again in a few minutes.', action: 'Try again', act: reload }
})
const loading = computed(() => !recording.value && !notice.value)

// The link follows the person, once the map they came for is there.
watch(
	() => recording.value && linkTo({ view: state.view, pick: pickedFlow.value?.id ?? '', at: state.selected, panel: state.panelPref }),
	(url) => url && url !== location.href && history.replaceState(history.state, '', url),
	{ flush: 'post' },
)

// A pinch over the panel or a bar would zoom the whole page. The canvas has its own answer to it.
const noPageZoom = (e: WheelEvent) => e.ctrlKey && e.preventDefault()
onMounted(() => {
	system.addEventListener('change', followSystem)
	window.addEventListener('wheel', noPageZoom, { passive: false })
})
onBeforeUnmount(() => {
	system.removeEventListener('change', followSystem)
	window.removeEventListener('wheel', noPageZoom)
})
</script>

<template>
	<FrappeUIProvider>
		<main class="fixed inset-0" style="overflow: clip" :style="canvasColours">
			<MapCanvas />
			<LoadingTiles v-if="loading" />
			<Notice v-if="notice" :title="notice.title" :text="notice.text" :action="notice.action" :busy="retrying" @act="notice.act?.()">
				<Spinner v-if="notice.making" size="md" class="mb-4 text-ink-gray-5" />
			</Notice>
			<Side :loading="loading" />
			<ViewControls v-if="!sheetOpen" />
			<Peek v-if="peek" />
		</main>
	</FrappeUIProvider>
</template>

<style>
/* A message stands clear of the view controls. */
[data-sonner-toaster] {
	--offset-bottom: 70px !important;
	--mobile-offset-bottom: 70px !important;
}
</style>
