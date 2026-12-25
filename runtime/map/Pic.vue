<script setup lang="ts">
// The picture of a page. The small one is there at once, and stays until the one of a newer recording or of the other theme
// is decoded; the large one is put over it once it is decoded, and only while the
// tile is big enough for it (`sharp`), so the swap shows no flash. A page with no picture is an empty frame with its name.
import { computed, ref, watch } from 'vue'
import { picUrl } from './recording'

const props = defineProps<{ pic: string; name: string; problem?: string; sharp?: boolean }>()

const wanted = computed(() => picUrl(props.pic, 's'))
const small = ref(wanted.value)
watch([wanted, () => props.pic], async ([url, pic], [, was]) => {
	if (url && small.value && pic === was) {
		const img = new Image()
		img.src = url
		await img.decode().catch(() => {})
	}
	if (url === wanted.value) small.value = url
})
const large = computed(() => (props.sharp ? picUrl(props.pic, 'l') : ''))
const ready = ref('')
watch(
	large,
	async (url) => {
		if (!url || ready.value === url) return
		const img = new Image()
		img.src = url
		await img.decode().catch(() => {})
		if (url === large.value && img.naturalWidth) ready.value = url
	},
	{ immediate: true },
)
const picture = 'pointer-events-none absolute inset-0 h-full w-full select-none'
</script>

<template>
	<div class="absolute inset-0 overflow-hidden" style="background: var(--canvas-2)">
		<template v-if="small">
			<img :src="small" alt="" draggable="false" :class="picture" />
			<img v-if="large && ready === large" :src="large" alt="" draggable="false" :class="picture" />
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
