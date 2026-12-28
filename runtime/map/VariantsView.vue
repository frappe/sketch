<script setup lang="ts">
// Variants on the canvas: every set as a section of its own, or one set as large as its options fit.
import { computed } from 'vue'
import { bringTile, near, tabStop, vSized } from './camera'
import { pickedFrom } from './compare'
import { FOOT } from './grid'
import type { Layout } from './layout'
import { dark } from './look'
import { defaultOf, optionsText, sets, type MapSet } from './model'
import { pickSet, pickedSet, state } from './store'
import { useOverview } from './overview'
import OptionTile from './OptionTile.vue'
import SectionHead from './SectionHead.vue'
import TruncText from './TruncText.vue'
import WrapTitle from './WrapTitle.vue'

const props = defineProps<{ layout: Layout }>()

const line = (k: number) => ({ strokeWidth: `${1 / k}px` })
const wrap = computed(() => props.layout.wrap!)
const byId = computed(() => new Map(sets.value.map((s) => [s.id, s])))
const heads = computed(() => (wrap.value.overview ? wrap.value.heads : []))
const shown = computed(() => (wrap.value.overview ? heads.value.flatMap((h) => byId.value.get(h.id) ?? []) : pickedSet.value ? [pickedSet.value] : []))
// A name comes and goes with the tiles under it (camera.ts `near`).
const named = computed(() => heads.value.filter((h) => byId.value.get(h.id)?.options.some((o) => near.has(o.pic))))
// The keyboard comes to the name of the set it is in, not to every one on the canvas.
const hasStop = (s: MapSet) => s.options.some((o) => o.pic === tabStop.value)
const where = (s: MapSet) => (s.where ? `on ${s.where}` : '')
// While an option is picked to compare with, the other sets step back, as the tiles do on the map.
const fade = (set: string) => (pickedFrom.value && pickedFrom.value !== set ? (dark.value ? 0.5 : 0.35) : undefined)

// The overview opens where the person is: the first set on the screen they were looking at, with its default selected.
useOverview('variants', () => {
	const set = state.screen ? shown.value.find((s) => s.screen === state.screen) : undefined
	return set && defaultOf(set).pic
}, bringTile)
</script>

<template>
	<WrapTitle v-if="wrap.title && pickedSet" :at="wrap.title" :title="pickedSet.name" :sub="[optionsText(pickedSet), where(pickedSet)].filter(Boolean).join(' ')" :more="pickedSet.under || undefined" />
	<SectionHead v-for="h in named" :key="h.id" :of="byId.get(h.id)?.options[0]?.pic" :at="h" :open-k="wrap.openK" :foot="FOOT.set" class="transition-opacity duration-150" :style="{ opacity: fade(h.id) }">
		<template v-if="byId.get(h.id)">
			<button
				type="button"
				data-no-pan
				class="min-w-0 rounded-1 text-base font-semibold leading-[1.35] text-ink-gray-9 underline-offset-[3px] outline-none hover:underline focus-visible:ring-2 focus-visible:ring-outline-gray-4"
				:tabindex="hasStop(byId.get(h.id)!) ? 0 : -1"
				:aria-label="`${byId.get(h.id)!.name}, ${optionsText(byId.get(h.id)!)}. Open the set`"
				@click="pickSet(h.id)"
			>
				<TruncText :text="byId.get(h.id)!.name" />
			</button>
			<TruncText :text="where(byId.get(h.id)!)" class="min-w-0 shrink-[9999] text-sm leading-[1.35] text-ink-gray-5" />
		</template>
	</SectionHead>
	<!-- From an option to the takes on it (branches.ts). -->
	<svg v-if="layout.tree" class="pointer-events-none absolute left-0 top-0 overflow-visible" width="1" height="1" fill="none" stroke="currentColor" stroke-linejoin="round" aria-hidden="true">
		<path v-sized="line" class="text-ink-gray-3" :d="layout.tree" />
	</svg>
	<template v-for="s in shown" :key="s.id">
		<template v-for="o in s.options" :key="o.pic">
			<OptionTile v-if="layout.tiles.get(o.pic)" :set="s" :option="o" :at="layout.tiles.get(o.pic)!" :above="!wrap.overview" :fade="fade(s.id)" />
		</template>
	</template>
</template>
