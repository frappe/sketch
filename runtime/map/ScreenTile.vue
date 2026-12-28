<script setup lang="ts">
// A screen on the map: its page, its name, and its address once there is room for it. The keys on a tile (Enter, Space, the
// arrows) are in keys.ts.
import { computed, ref } from 'vue'
import type { Screen } from '../record/types'
import { near, sharp, tabStop, vSized, view } from './camera'
import { nameScale, namesFit, tileRadius, type Placed } from './layout'
import { screenPic, state } from './store'
import Pic from './Pic.vue'
import ProblemMark from './ProblemMark.vue'
import TileEdge from './TileEdge.vue'
import TruncText from './TruncText.vue'

const props = defineProps<{ screen: Screen; at: Placed; opacity: number }>()

const selected = computed(() => state.selected === props.screen.id)
const focused = ref(false)
const drawn = computed(() => near.has(props.screen.id))
const radius = computed(() => tileRadius(props.at.body.w))
// A tile with a tree line under it keeps its name clear of the line on the left. The same space on the right centres the
// name, and is given up first when the name needs it.
const clear = computed(() => `${(props.at.trunk! / props.at.cell.w) * 100}%`)
// Names that are faded out are left as they are.
const words = (k: number) => (namesFit(props.at.cell.w, k) ? { width: `${100 / nameScale(k)}%`, transform: `scale(${nameScale(k)})` } : {})
</script>

<template>
	<div
		:data-tile-id="screen.id"
		role="button"
		:tabindex="tabStop === screen.id ? 0 : -1"
		:aria-label="screen.name"
		:aria-pressed="selected"
		class="group absolute cursor-pointer outline-none transition-opacity duration-150"
		:style="{ left: `${at.cell.x}px`, top: `${at.cell.y}px`, width: `${at.cell.w}px`, opacity }"
		@focus="focused = ($event.target as HTMLElement).matches(':focus-visible')"
		@blur="focused = false"
	>
		<div class="relative" :style="{ height: `${at.body.h}px` }">
			<div data-page class="relative h-full w-full overflow-hidden" :style="{ borderRadius: `${radius}px` }">
				<Pic v-if="drawn" :pic="screenPic(screen.id)" :name="screen.name" :problem="screen.problem" :sharp="sharp.has(screen.id)" />
			</div>
			<TileEdge v-if="drawn" :on="selected || focused" :r="radius" />
		</div>
		<!-- The words are 13px and 12px on screen at 100% and stop growing there. Too small to read, they fade and leave their
		space. -->
		<div v-if="drawn" v-sized="words" class="mt-1.5 origin-top-left text-center">
			<div class="flex items-center justify-center" style="opacity: var(--names); transition: opacity var(--fade)">
				<span v-if="at.trunk" :style="{ flex: `0 0 ${clear}` }" />
				<ProblemMark v-if="screen.problem" :problem="screen.problem" class="mr-1 text-[13px]" />
				<TruncText :text="screen.name" class="min-w-0 text-[13px] leading-[1.4]" :class="selected ? 'text-ink-gray-9' : 'text-ink-gray-7'" />
				<span v-if="at.trunk" :style="{ flex: `0 99999 ${clear}` }" />
			</div>
			<TruncText v-if="view.paths" :text="screen.path" class="text-xs leading-[1.4] text-ink-gray-5" />
		</div>
	</div>
</template>
