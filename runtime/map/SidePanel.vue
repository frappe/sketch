<script setup lang="ts">
// What the panel lists, for the view that is open: the screens by area, the flows with how many steps each has, the sets of
// variants with their options, or the screens that have states. The first row of the last two is all of them.
import { computed, nextTick, onMounted, watch } from 'vue'
import { ScrollArea, Skeleton, TextInput } from 'frappe-ui'
import { pickScreen } from './camera'
import { countText } from './shape'
import { isUnused, optionsText, pending, sets, stateAreas, statesText, type MapSet } from './model'
import { areaRows, flowRows, model, pickFlow, pickSet, pickStates, pickedFlow, pickedSet, pickedStates, setRows, state, stateRows, UNUSED, usedSets } from './store'
import PanelList, { type Row, type Section } from './PanelList.vue'
import TalkPanel from './TalkPanel.vue'
import { freshIn } from '../shell/badges'

const props = defineProps<{ loading: boolean }>()

const onMap = computed(() => state.view === 'screens')
// All of them, but not while a search is on: that is for one of them.
const ALL = '*'
const all = (label: string, n: number, unit: string, active: boolean): Section[] => (state.query[state.view].trim() ? [] : [{ key: ALL, rows: [{ key: ALL, label, count: n, tip: `${n} ${unit}${n === 1 ? '' : 's'}`, active }] }])
// Areas that are one screen of the same name follow each other as one list, with no line between them.
function inAreas(areas: Section[]): Section[] {
	const out: Section[] = []
	for (const a of areas) {
		const own = a.rows.length === 1 && a.rows[0].label === a.label
		const last = out[out.length - 1]
		if (own && last && !last.label) last.rows.push(...a.rows)
		else out.push(own ? { key: a.key, rows: [...a.rows] } : a)
	}
	return out
}
const sections = computed<Section[]>(() => {
	if (state.view === 'variants') {
		const row = (s: MapSet): Row => {
			const fresh = freshIn(s.options.map((o) => o.value))
			return { key: s.id, label: s.name, count: s.options.length, tip: [optionsText(s), s.where && `on ${s.where}`].filter(Boolean).join(' '), dot: fresh ? `${fresh} new since you last looked` : '', active: pickedSet.value?.id === s.id }
		}
		const [rows, unused] = [setRows.value.filter((s) => !isUnused(s)).map(row), setRows.value.filter(isUnused).map(row)]
		return [
			...(rows.length ? [...all('All variants', usedSets.value.length, 'set', !pickedSet.value), { key: 'variants', rows }] : []),
			...(unused.length ? [{ key: UNUSED, label: `Not used on any page · ${unused.length}`, rows: unused }] : []),
		]
	}
	if (state.view === 'states') {
		const areas = inAreas(
			stateRows.value.map((a) => ({
				key: `states ${a.name}`,
				label: a.name,
				rows: a.screens.map((s): Row => ({ key: s.screen.id, label: s.screen.name, count: s.count, tip: statesText(s), active: pickedStates.value?.screen.id === s.screen.id })),
			})),
		)
		const n = stateAreas.value.reduce((sum, a) => sum + a.screens.length, 0)
		return areas.length ? [...all('All states', n, 'screen', !pickedStates.value), ...areas] : []
	}
	if (onMap.value) return inAreas(areaRows.value.map((a) => ({ key: a.name, label: a.name, rows: a.screens.map((s) => ({ key: s.id, label: s.name, active: state.selected === s.id })) })))
	const rows = flowRows.value.map((f) => ({ key: f.id, label: f.name, count: f.steps.length, tip: countText(f), active: pickedFlow.value?.id === f.id }))
	return rows.length ? [{ key: 'flows', rows }] : []
})
const none = computed(() => !{ screens: model.value.screens.size, flows: model.value.flows.length, variants: sets.value.length, states: stateAreas.value.length }[state.view])
const what = computed(() => state.view)
// Options and states come after the screens and the flows.
const waiting = computed(() => props.loading || (none.value && pending.value && (state.view === 'variants' || state.view === 'states')))
function pick(key: string) {
	if (state.view === 'variants') pickSet(key === ALL ? '' : key)
	else if (state.view === 'states') pickStates(key === ALL ? '' : key)
	else if (onMap.value) pickScreen(key)
	else pickFlow(key)
}
// From the search: Enter opens the first match, and the arrow goes down into the list.
const toFirst = () => document.querySelector<HTMLElement>('.map-row button, button.map-row')?.focus()
function pickFirst() {
	const first = state.query[state.view].trim() && sections.value[0]?.rows[0]
	if (first) pick(first.key)
}

// What was picked on the canvas is in sight in the list too.
const reveal = () => nextTick(() => document.querySelector('[data-slot=sidebar] [data-active]')?.scrollIntoView({ block: 'nearest' }))
onMounted(reveal)
watch([() => state.selected, () => state.view, () => state.setId, () => state.stateScreen, () => props.loading], reveal)
</script>

<template>
	<TalkPanel v-if="state.talk" />
	<div v-else-if="waiting" class="flex flex-col gap-3 px-4.5 pt-2" aria-hidden="true">
		<Skeleton v-for="w in [60, 78, 52, 70, 64, 44]" :key="w" class="h-4 rounded-4" :style="{ width: `${w}%` }" />
	</div>
	<template v-else>
		<div v-if="!none" class="px-2.5 pb-2.5">
			<TextInput v-model="state.query[state.view]" data-search :placeholder="`Search ${what}`" :aria-label="`Search ${what}`" @keydown.enter.prevent="pickFirst" @keydown.down.prevent="toFirst">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
		</div>
		<ScrollArea class="min-h-0 flex-1" viewport-class="px-2.5 pb-6">
			<PanelList :sections="sections" :none="none" :no-match="`No ${what} match`" :query="state.query[state.view]" @pick="pick" />
		</ScrollArea>
	</template>
</template>
