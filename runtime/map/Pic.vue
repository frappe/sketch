<script setup lang="ts">
// The picture of a page. The small one is there at once, and stays until the one of a newer recording or of the other theme
// is decoded; the page itself is drawn over it only while the tile is big enough for it (`sharp`, Copy.vue), so the swap
// shows no flash. A page with no picture is an empty frame with its name.
// One that could not be kept has a large picture for that.
// `part`: only this part of the page, which has one picture at twice its size, or else is cut out of the page's. The tile
// of a flat one is higher than it is (grid.ts), and it stays in its own proportions there. `sheet`: what of the page that
// picture has on it, when that is more than the part. `card`: it is a card by itself, on a picture with nothing behind it.
// `reach`: `page` hands over the page that is drawn, for what scrolls on it (Scrolls.vue).
import { computed, ref, watch } from 'vue'
import { PAGE, type Rect } from './layout'
import { copyAt, picUrl } from './recording'
import Copy from './Copy.vue'

const props = defineProps<{ pic: string; name: string; problem?: string; sharp?: boolean; part?: Rect; sheet?: Rect; card?: boolean; reach?: boolean }>()
defineEmits<{ page: [page: HTMLElement | null] }>()

const cutOut = computed(() => (props.part ? picUrl(props.pic, 'p') : ''))
const wanted = computed(() => cutOut.value || picUrl(props.pic, 's'))
const small = ref(wanted.value)
watch([wanted, () => props.pic], async ([url, pic], [, was]) => {
	if (url && small.value && pic === was) {
		const img = new Image()
		img.src = url
		await img.decode().catch(() => {})
	}
	if (url === wanted.value) small.value = url
})
const closer = computed(() => props.sharp && !cutOut.value)
const copied = computed(() => closer.value && !!copyAt(props.pic))
const large = computed(() => (closer.value && !copied.value ? picUrl(props.pic, 'l') : ''))
const picture = 'pointer-events-none absolute inset-0 h-full w-full max-w-none select-none'
const percent = (n: number, of: number) => `${(n / of) * 100}%`
const place = computed(() => {
	const p = props.part
	const on = cutOut.value ? props.sheet : { x: 0, y: 0, ...PAGE }
	return p && on ? { width: percent(on.w, p.w), height: percent(on.h, p.h), left: percent(on.x - p.x, p.w), top: percent(on.y - p.y, p.h) } : undefined
})
const alone = computed(() => props.card && !!cutOut.value)
</script>

<template>
	<div class="absolute inset-0 [border-radius:inherit]" :class="alone ? '' : 'overflow-hidden'" :style="{ background: alone ? undefined : 'var(--canvas-2)' }">
		<template v-if="small">
			<img :src="small" alt="" draggable="false" decoding="async" :class="[picture, cutOut && !sheet && 'object-contain']" :style="place" />
			<div v-if="copied" class="absolute inset-0" :style="place"><Copy :pic="pic" :reach="reach" @page="(page: HTMLElement | null) => $emit('page', page)" /></div>
			<img v-else-if="large" :key="large" :src="large" alt="" draggable="false" decoding="async" :class="picture" :style="place" />
		</template>
		<!-- Its words are sized by the frame, so they fit a tile and the enlarged page alike. -->
		<div v-else class="flex h-full w-full items-center justify-center" style="container-type: inline-size">
			<div class="px-[8cqw] text-center leading-[1.4] [overflow-wrap:anywhere]">
				<p class="line-clamp-2 font-medium text-ink-gray-6" style="font-size: 5cqw">{{ name }}</p>
				<p v-if="problem" class="mt-[1cqw] line-clamp-4 text-ink-gray-5" style="font-size: 3.6cqw">{{ problem }}</p>
			</div>
		</div>
	</div>
</template>
