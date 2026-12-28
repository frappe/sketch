<script setup lang="ts">
// The comments, or the notes for the agent, in the panel: the viewer's own lists. A row opens its thread or note on its tile,
// wherever on the canvas that is.
import { computed, onBeforeUnmount, ref } from 'vue'
import { Button, Tooltip, toast } from 'frappe-ui'
import { buildPrompt, clearNotes, copyText, markSent, notes, type Note } from '../shell/annotate'
import CanvasComments from '../shell/CanvasComments.vue'
import CanvasNotes from '../shell/CanvasNotes.vue'
import { saveState } from '../shell/notes'
import { PANEL_W, RAIL_W, narrow, state } from './store'
import { box, chooseNote, chooseThread, close, tileHere } from './talk'

// The scroll area would be as wide as its longest row.
const width = computed(() => (narrow.value ? `calc(100vw - ${RAIL_W + 20}px)` : `${PANEL_W - 20}px`))
const here = (n: Note) => !!n.tile && !!tileHere({ route: n.route, tile: n.tile }, n.id)
const plural = (n: number) => `${n} ${n === 1 ? 'note' : 'notes'}`

// What the agent has not been given yet, or all of it again.
async function copy() {
	const unsent = notes.value.filter((n) => !n.sent)
	const list = unsent.length ? unsent : notes.value
	if (!(await copyText(buildPrompt(list)))) return toast.error('Could not copy to the clipboard')
	markSent(list.map((n) => n.id))
	toast.success(`Copied ${plural(list.length)}`)
}
// The first click asks, and a second one within 3 seconds clears.
const sure = ref(false)
let timer: ReturnType<typeof setTimeout>
function clear() {
	clearTimeout(timer)
	sure.value = !sure.value
	if (sure.value) return void (timer = setTimeout(() => (sure.value = false), 3000))
	close()
	clearNotes()
}
onBeforeUnmount(() => clearTimeout(timer))
const SAVES = {
	saved: { text: 'Saved', icon: 'lucide-check' },
	saving: { text: 'Saving…', icon: 'lucide-loader-circle animate-spin motion-reduce:animate-none' },
	error: { text: 'Not saved', icon: 'lucide-triangle-alert' },
}
</script>

<template>
	<div class="flex min-h-0 flex-1 flex-col px-2.5 pb-2.5">
		<CanvasComments v-if="state.talk === 'comments'" class="min-h-0 flex-1" :hide-button="false" :width="width" @choose="chooseThread" />
		<template v-else>
			<CanvasNotes class="min-h-0 flex-1" :hide-button="false" :width="width" :selected="box?.note" :here="here" @choose="chooseNote" />
			<div v-if="notes.length" class="-mx-2.5 mt-1 flex flex-wrap items-center gap-1 border-t border-outline-gray-2 px-2.5 pt-2.5">
				<span class="flex items-center gap-1 px-1 text-p-sm" :class="saveState === 'error' ? 'text-ink-red-7' : 'text-ink-gray-5'" role="status">
					<span class="size-3.5 shrink-0" :class="SAVES[saveState].icon" aria-hidden="true" />
					{{ SAVES[saveState].text }}
				</span>
				<Button class="ml-auto" :variant="sure ? 'subtle' : 'ghost'" :theme="sure ? 'red' : 'gray'" :label="sure ? `Clear ${plural(notes.length)}` : 'Clear all'" @click="clear" />
				<Tooltip v-if="!sure" text="Copy prompt for your agent">
					<Button variant="subtle" icon="lucide-copy" aria-label="Copy prompt" @click="copy" />
				</Tooltip>
			</div>
		</template>
	</div>
</template>
