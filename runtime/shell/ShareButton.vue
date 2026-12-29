<script setup lang="ts">
// Share, at the top right of the owner's own Page: the gallery's Share dialog, over the page they are reading. Shell.vue
// draws it for the owner of a Page and nobody else; the server checks the owner again on every call the dialog makes.
// The dialog's code comes on its own once the page has drawn, so no other reader ever loads it.
import { computed, markRaw, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch, watchEffect, type Component } from 'vue'
import { Button, toast } from 'frappe-ui'
import { vPointerFocus } from '../../frontend/src/pointerFocus'
import { showAddress } from './address'
import { canvas } from './canvas'
import { INSET } from './corner'
import { page, post } from './frame'
import { GAP, chrome, phone } from './view'

defineProps<{ slug: string; csrfToken: string }>()

const el = ref<HTMLElement | null>(null)
const dialog = shallowRef<Component | null>(null)
const open = ref(false)
const waiting = ref(false)

async function load() {
	dialog.value ??= markRaw((await import('../../frontend/src/viewer/PageShare.vue')).default)
}
async function share() {
	if (!dialog.value && !(await fetched())) return
	open.value = true
}
// Pressed before the code was there: the button waits for it. False when it never came.
async function fetched() {
	waiting.value = true
	try {
		await load()
	} catch {
		// A browser keeps a failed import and never asks again, so only a fresh page helps.
		toast.error("Couldn't open Share. Reload the page and try again.", { id: 'share-failed' })
	} finally {
		waiting.value = false
	}
	// The dialog reads the people when it goes from closed to open, so it is drawn closed first. A waiting button drops
	// the focus, and the dialog gives the focus back to where it was.
	await nextTick()
	el.value?.querySelector('button')?.focus()
	return !!dialog.value
}
// One that fails here is told on the press.
onMounted(() => void load().catch(() => {}))

// The canvas has the whole window, and a dialog of the page's own is over everything of the page.
const shown = computed(() => !canvas.open && !page.dialogOpen)
// The room it takes, for the pill and the annotate bar when they are dragged to this corner (view.ts belowShare).
watchEffect(() => (chrome.share = shown.value && el.value ? { width: el.value.offsetWidth, height: el.value.offsetHeight } : null), { flush: 'post' })
onBeforeUnmount(() => (chrome.share = null))
// A Page's row of contents, stuck to the top of a narrow window, ends before Share. A fresh frame hears it again.
let width = 0
watch(
	[() => page.ready, phone, () => chrome.share?.width],
	() => {
		width = chrome.share?.width || width
		if (page.ready && width) post('display', { shareRoom: phone.value ? 0 : INSET + width + GAP })
	},
	{ flush: 'post' },
)
</script>

<template>
	<div v-show="shown" ref="el" data-sketch-ui="share" class="pointer-events-auto fixed right-3 top-3 z-50 print:hidden">
		<Button v-pointer-focus variant="solid" label="Share" :loading="waiting" @click="share" />
	</div>
	<component :is="dialog" v-if="dialog" v-model:open="open" :slug="slug" :csrf-token="csrfToken" @address="showAddress" />
</template>
