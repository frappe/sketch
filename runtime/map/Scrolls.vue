<script setup lang="ts">
// What scrolls on the enlarged page, over its picture: each part of the page scrolls by itself, as it does in the
// prototype, starting where it was when the picture was taken. What lies over a part (a fixed bar, a toast) is cut out of
// the picture and stays where it is. The glow on the next step's control scrolls along with the part it is in.
import { computed, ref, watch } from 'vue'
import type { Spot } from '../record/types'
import { PAGE } from './layout'
import type { NextStep } from './peek'
import { picUrl, scrollsOf, type Scrolls } from './recording'
import NextGlow from './NextGlow.vue'

const props = defineProps<{ pic: string; scale: number; glows: NextStep[]; beat: number }>()
const emit = defineEmits<{ page: []; next: [key: string] }>()

// On show once every tall picture is decoded, so nothing flashes; until then the picture under it is the page.
const wanted = computed(() => ({ pic: props.pic, picture: picUrl(props.pic, 'l'), ...scrollsOf(props.pic) }))
const shown = ref<(Scrolls & { pic: string; picture: string }) | null>(null)
watch(
	wanted,
	async (want) => {
		if (shown.value?.pic !== want.pic) shown.value = null
		const fetched = await Promise.all(
			want.parts.map(async ({ url }) => {
				const img = new Image()
				img.src = url
				await img.decode().catch(() => {})
				return img.naturalWidth > 0
			}),
		)
		if (want === wanted.value) shown.value = fetched.every(Boolean) ? want : null
	},
	{ immediate: true },
)

const px = (n: number) => `${n * props.scale}px`
const place = ([x, y, w, h]: readonly number[]) => ({ left: px(x), top: px(y), width: px(w), height: px(h) })
const holds = ([x, y, w, h]: readonly number[], s: Spot) => s.x + s.w / 2 > x && s.x + s.w / 2 < x + w && s.y + s.h / 2 > y && s.y + s.h / 2 < y + h
const over = computed(() => shown.value?.over ?? [])
const partOf = (s: Spot) => (over.value.some((o) => holds(o, s)) ? -1 : (shown.value?.parts ?? []).findIndex((p) => holds(p.at, s)))
const glowsIn = (i: number) => props.glows.filter((g) => partOf(g.at!) === i)
const inside = (s: Spot, i: number): Spot => {
	const { at, top } = shown.value!.parts[i]
	return { ...s, x: s.x - at[0], y: s.y - at[1] + top }
}

// Where it was scrolled to when the picture was taken, and the same place when the window changes size.
const els = ref<HTMLElement[]>([])
const vStart = {
	mounted: (el: HTMLElement, { value }: { value: number }) => (el.scrollTop = value * props.scale),
}
watch(
	() => props.scale,
	(now, was) => els.value.forEach((el) => (el.scrollTop *= now / was)),
	{ flush: 'post' },
)

// By the wheel over something that does not scroll itself, or by the keys: the part under the pointer, or the largest.
function scrollBy(dy: number, at?: { x: number; y: number }) {
	const el = at
		? els.value.find((e) => {
				const r = e.getBoundingClientRect()
				return at.x >= r.left && at.x < r.right && at.y >= r.top && at.y < r.bottom
			})
		: els.value[0]
	el?.scrollBy({ top: dy })
}
defineExpose({ scrollBy, page: () => (els.value[0]?.clientHeight ?? 0) * 0.85 })
</script>

<template>
	<template v-if="shown">
		<div
			v-for="(part, i) in shown.parts"
			:key="`${shown.pic} ${i}`"
			ref="els"
			v-start="part.top"
			data-scrolls
			tabindex="-1"
			class="absolute overflow-y-auto overflow-x-hidden overscroll-contain outline-none"
			:style="place(part.at)"
			@click="emit('page')"
		>
			<div class="relative w-full" :style="{ height: px(part.full) }">
				<img :src="part.url" alt="" draggable="false" class="pointer-events-none absolute inset-0 h-full w-full select-none" />
				<NextGlow v-for="n in glowsIn(i)" :key="`${n.key} ${beat}`" :at="inside(n.at!, i)" :scale="scale" :name="n.name" @click.stop="emit('next', n.key)" />
			</div>
		</div>
		<div v-for="(o, i) in shown.over" :key="`${shown.pic} over ${i}`" class="pointer-events-none absolute overflow-hidden" :style="place(o)">
			<img
				:src="shown.picture"
				alt=""
				draggable="false"
				class="absolute max-w-none select-none"
				:style="{ left: px(-o[0]), top: px(-o[1]), width: px(PAGE.w), height: px(PAGE.h) }"
			/>
		</div>
	</template>
	<NextGlow v-for="n in glowsIn(-1)" :key="`${pic} ${n.key} ${beat}`" :at="n.at!" :scale="scale" :name="n.name" @click="emit('next', n.key)" />
</template>
