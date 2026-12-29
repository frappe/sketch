<script setup lang="ts">
// A prototype's canvas: every screen and how they hang together, what people do in it step by step, the options that were
// drawn of its parts, and what a screen looks like when something is off. It fills the
// window, and the rail with its panel, the view controls and the enlarged page float over it.
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { FrappeUIProvider, Spinner } from 'frappe-ui'
import { showAddress } from '../shell/address'
import { applyTheme, initTheme, preferenceNow, resolveTheme, urlTheme } from '../shell/theme'
import { initApi } from '../shell/api'
import { boot, canEdit, signedIn } from './boot'
import { linkTo } from './link'
import { canvasColours } from './look'
import { peek } from './peek'
import { recording, retry, retrying, status, unreachable } from './recording'
import { pending, sets, stateAreas } from './model'
import { copyPrompt } from './prompts'
import { initOptions } from './options'
import { model, picked, sheetOpen, state } from './store'
import { initTalk, openCommenting, openLinked } from './talk'
import ConfirmVariantDialog from './ConfirmVariantDialog.vue'
import Compare from './Compare.vue'
import LoadingTiles from './LoadingTiles.vue'
import MapCanvas from './MapCanvas.vue'
import Notice from './Notice.vue'
import Peek from './Peek.vue'
import OptionBar from './OptionBar.vue'
import Side from './Side.vue'
import TalkLayer from './TalkLayer.vue'
import Tools from './Tools.vue'
import ViewControls from './ViewControls.vue'

document.title = `${boot.title} · Canvas`
showAddress(boot.address)
initApi(boot.name, boot.csrf_token)
initTheme(boot.prototype_theme, signedIn)
applyTheme(resolveTheme())
initTalk()
initOptions()
openLinked()
openCommenting()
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
		if (state.view === 'variants' && !sets.value.length)
			return pending.value ? null : { title: canEdit ? 'No variants yet' : 'No variants', text: 'Options of the same screen or part of it, side by side, to pick one.', ...(canEdit ? { action: 'Copy prompt', act: () => copyPrompt('variants') } : {}) }
		if (state.view === 'states' && !stateAreas.value.length)
			return pending.value ? null : { title: canEdit ? 'No states yet' : 'No states', text: 'What a screen looks like when it is empty, loading, or something went wrong.', ...(canEdit ? { action: 'Copy prompt', act: () => copyPrompt('states') } : {}) }
		return null
	}
	if (unreachable.value) return { title: 'This canvas could not be loaded', text: 'Check your connection and try again.', action: 'Try again', act: reload }
	if (s.stamp) return null
	if (s.recording) return { title: 'Making the canvas', text: 'Sketch is opening every screen and trying the flows. It takes about a minute.', making: true }
	if (s.state === 'failed') return { title: 'This canvas could not be made', text: s.error, action: canEdit ? 'Try again' : undefined, act: retry }
	return { title: 'The canvas could not be started', text: 'Too many of them are being made right now. Try again in a few minutes.', action: 'Try again', act: reload }
})
const loading = computed(() => !notice.value && (!recording.value || (pending.value && ((state.view === 'variants' && !sets.value.length) || (state.view === 'states' && !stateAreas.value.length)))))

// The link follows the person, once the canvas they came for is there.
watch(
	() => recording.value && linkTo({ view: state.view, pick: picked.value, at: state.selected, panel: state.panelPref }),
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
			<template v-if="!sheetOpen">
				<ViewControls />
				<Tools />
				<OptionBar />
			</template>
			<TalkLayer />
			<Compare v-if="state.compare" />
			<Peek v-if="peek" />
			<ConfirmVariantDialog />
		</main>
	</FrappeUIProvider>
</template>

<style>
/* A message stands clear of the bars at the foot of the canvas and flush with their edge, as on the prototype's own page
   (runtime/shell/toasts.ts): on a phone the bar of a selected option is under it too. */
[data-sonner-toaster] {
	--offset-bottom: 66px !important;
	--offset-right: 16px !important;
	--mobile-offset-bottom: 112px !important;
	--mobile-offset-left: 12px !important;
	--mobile-offset-right: 12px !important;
}
</style>
