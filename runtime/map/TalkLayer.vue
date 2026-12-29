<script setup lang="ts">
// The box of a comment or a note, beside its pin: the viewer's own boxes. While the canvas moves the box is moved with it as
// one element; at rest it is told where it stands, and finds its side of the pin again.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import CommentPopover from '../shell/CommentPopover.vue'
import NotePopover from '../shell/NotePopover.vue'
import { layout, onMove, pointOn, view } from './camera'
import { box, boxThread, boxTurn, cancelNote, close, deleteNote, onCreated, saveNote, toNote, words } from './talk'

const holder = ref<HTMLElement>()
const menus = ref<HTMLElement>()
const at = ref({ x: 0, y: 0 })
const here = () => (box.value?.at ? box.value.at : box.value && pointOn(box.value.key, box.value.fx, box.value.fy))
// Clear of the tools at the foot of the canvas.
const avoid = ref<{ left: number; right: number; top: number; bottom: number } | null>(null)
function rest() {
	const p = here()
	if (!p) return
	at.value = p
	avoid.value = document.querySelector('[role=toolbar][aria-label=Tools]')?.getBoundingClientRect() ?? null
	if (holder.value) holder.value.style.transform = ''
}
watch(boxTurn, rest, { flush: 'sync' })
watch(
	() => view.moving,
	(moving) => moving || rest(),
)
const stop = onMove(() => {
	const p = here()
	if (p && holder.value) holder.value.style.transform = `translate(${p.x - at.value.x}px, ${p.y - at.value.y}px)`
})
onBeforeUnmount(stop)
// Its tile is not on the canvas any more: another view, or a newer recording.
watch(layout, async () => {
	await nextTick()
	if (box.value?.key && !layout.value?.tiles.has(box.value.key)) close()
})
onMounted(rest)
</script>

<template>
	<div class="pointer-events-none fixed inset-0 z-40">
		<div v-if="box" ref="holder" class="absolute inset-0">
			<NotePopover
				v-if="box.kind === 'note'"
				:key="`note ${boxTurn}`"
				v-model="words"
				:x="at.x"
				:y="at.y"
				:component="box.place"
				:extra="0"
				:editing="!!box.note"
				:avoid="avoid"
				@save="saveNote"
				@cancel="cancelNote"
				@delete="deleteNote"
			/>
			<CommentPopover
				v-else
				:key="`comment ${boxTurn}`"
				v-model="words"
				:x="at.x"
				:y="at.y"
				:anchor="box.anchor"
				:thread="boxThread"
				:component="box.place"
				:extra="0"
				:avoid="avoid"
				:panel="null"
				:menu-host="menus"
				@created="onCreated"
				@gone="close"
				@noted="toNote"
				@close="close"
			/>
		</div>
		<!-- Over the boxes: their menus, and the one of the comments list, open here. -->
		<div ref="menus" data-annotate-menus class="pointer-events-auto fixed left-0 top-0 z-[2147482999] size-0" />
	</div>
</template>
