<script setup lang="ts">
// States on the canvas: every screen's states in blocks by area, or one screen's on its own.
import { computed } from 'vue'
import { Button, Dropdown } from 'frappe-ui'
import { askFor, askableOn } from './ask'
import { bringTile, near, vSized, view } from './camera'
import { FOOT } from './grid'
import { tileRadius, type Layout } from './layout'
import { stateAreas, stateAt, stateLines, statesCount, type StateLine } from './model'
import { pickedStates, state } from './store'
import { useOverview } from './overview'
import DashedEdge from './DashedEdge.vue'
import SectionHead from './SectionHead.vue'
import StateHead from './StateHead.vue'
import StateTile from './StateTile.vue'
import TruncText from './TruncText.vue'
import WrapTitle from './WrapTitle.vue'

const props = defineProps<{ layout: Layout }>()

const wrap = computed(() => props.layout.wrap!)
const byId = computed(() => new Map(stateLines.value.map((l) => [l.id, l])))
const lines = computed(() => wrap.value.rows.flatMap((row) => (byId.value.get(row.id) ? [{ row, line: byId.value.get(row.id)! }] : [])))
// A name comes and goes with the tiles under it (camera.ts `near`).
const isNear = (line: StateLine) => line.tiles.some((t) => near.has(t.key))
const named = computed(() => lines.value.filter(({ line }) => isNear(line)))
const areaHeads = computed(() => {
	const areas = new Set(stateAreas.value.filter((a) => a.screens.some((s) => s.lines.some(isNear))).map((a) => a.name))
	return wrap.value.heads.filter((h) => areas.has(h.id))
})
const firstOf = (area: string) => stateAreas.value.find((a) => a.name === area)?.screens[0]?.lines[0]?.tiles[0]?.key
// The line the pointer is over, for its "+".
const over = computed(() => stateAt(state.hovered)?.line.id)
const slot = computed(() => wrap.value.slot)
const more = computed(() => (slot.value && pickedStates.value ? askableOn(pickedStates.value.screen.id).map((name) => ({ label: name, onClick: () => askFor(pickedStates.value!.screen.id, name) })) : []))
const upright = (k: number) => ({ transform: `scale(${1 / k})` })

// The overview opens where the person is: at the screen they were looking at, with its default selected.
useOverview('states', () => (state.screen ? `st:${state.screen}` : undefined), bringTile)
</script>

<template>
	<template v-if="wrap.overview">
		<!-- An area's name: a click zooms to it (MapCanvas.vue), as on the map. -->
		<SectionHead v-for="h in areaHeads" :key="h.id" :of="firstOf(h.id)" :at="h" :open-k="wrap.openK" :foot="h.own && view.names ? FOOT.own : FOOT.area" :least="view.names ? 24 : 0">
			<h3 v-if="!h.own || !view.names" :data-section="h.id" class="min-w-0 cursor-pointer text-base font-semibold leading-[1.35] text-ink-gray-9"><TruncText :text="h.id" /></h3>
		</SectionHead>
		<template v-if="view.names">
			<StateHead v-for="{ row, line } in named" :key="line.id" :line="line" :at="row" :open-k="wrap.openK" :over="over === line.id" />
		</template>
	</template>
	<template v-else-if="pickedStates && wrap.title">
		<WrapTitle :at="wrap.title" :title="pickedStates.screen.name" :sub="statesCount(pickedStates)" />
		<!-- The states of an option of a set on this screen stand under a name of their own. -->
		<SectionHead v-for="h in wrap.heads" :key="h.id" :at="h" :open-k="wrap.openK" :foot="40" :least="40">
			<h3 class="min-w-0 text-base font-semibold leading-[1.35] text-ink-gray-9"><TruncText :text="byId.get(h.id)?.title ?? ''" /></h3>
		</SectionHead>
	</template>
	<template v-for="{ line } in lines" :key="line.id">
		<template v-for="t in line.tiles" :key="t.key">
			<StateTile v-if="layout.tiles.get(t.key)" :line="line" :tile="t" :at="layout.tiles.get(t.key)!" :above="!wrap.overview" />
		</template>
	</template>
	<!-- The place after the last one: ask for a state this screen does not have. -->
	<div v-if="slot && more.length" class="absolute flex items-center justify-center" :style="{ left: `${slot.x}px`, top: `${slot.y}px`, width: `${slot.w}px`, height: `${slot.h}px` }">
		<DashedEdge :w="slot.w" :h="slot.h" :r="tileRadius(slot.w)" tone="border-outline-gray-3" />
		<div v-sized="upright" data-no-pan>
			<Dropdown :options="more" align="center">
				<Button variant="ghost" size="sm" icon-left="lucide-plus" label="Ask for a state" class="!text-ink-gray-6" />
			</Dropdown>
		</div>
	</div>
</template>
