<script setup lang="ts">
// The page itself over its picture, sharp at any size (copies.ts). It is there once it is painted, and goes at once when
// the theme or the recording changes: the picture under it is the right one by then. `reach`: `page` hands over the
// drawn page, to be scrolled from here, and is drawn without waiting for its turn.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useElementSize } from '@vueuse/core'
import { drawCopy, inTurn } from './copies'
import { PAGE } from './layout'
import { copyAt } from './recording'

const props = defineProps<{ pic: string; reach?: boolean }>()
const emit = defineEmits<{ page: [doc: Document | null] }>()

const box = ref<HTMLElement>()
const stage = ref<HTMLElement>()
const { width } = useElementSize(box)
let frame: HTMLIFrameElement | null = null

let gone = new AbortController()
function clear() {
	gone.abort()
	frame?.remove()
	frame = null
	emit('page', null)
}
async function draw() {
	clear()
	const { signal } = (gone = new AbortController())
	const at = copyAt(props.pic)
	if (!at) return
	const go = async () => (signal.aborted ? null : drawCopy(at, stage.value!, !!props.reach, signal))
	const drawn = await (props.reach ? go() : inTurn(go)).catch(() => null)
	if (!drawn) return
	frame = drawn
	if (props.reach) emit('page', frame.contentDocument)
}
watch(
	() => JSON.stringify(copyAt(props.pic)),
	() => void draw(),
)
onMounted(draw)
onBeforeUnmount(clear)
</script>

<template>
	<div ref="box" class="pointer-events-none absolute inset-0 overflow-hidden">
		<div ref="stage" class="absolute left-0 top-0 origin-top-left" :style="{ width: `${PAGE.w}px`, height: `${PAGE.h}px`, transform: `scale(${(width || 1) / PAGE.w})` }" />
	</div>
</template>
