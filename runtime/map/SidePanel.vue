<script setup lang="ts">
// What the panel lists, for the view that is open: the screens by area, or the flows with how many steps each has.
import { computed, nextTick, onMounted, watch } from 'vue'
import { ScrollArea, Skeleton, TextInput } from 'frappe-ui'
import { pickScreen } from './camera'
import { countText } from './shape'
import { areaRows, flowRows, model, pickFlow, pickedFlow, state } from './store'
import ConnectionsPanel from './ConnectionsPanel.vue'
import PanelList, { type Section } from './PanelList.vue'

const props = defineProps<{ loading: boolean }>()

const onMap = computed(() => state.view === 'screens')
const sections = computed<Section[]>(() => {
	if (onMap.value) return areaRows.value.map((a) => ({ key: a.name, label: a.name, rows: a.screens.map((s) => ({ key: s.id, label: s.name, active: state.selected === s.id })) }))
	const rows = flowRows.value.map((f) => ({ key: f.id, label: f.name, count: f.steps.length, tip: countText(f), active: pickedFlow.value?.id === f.id }))
	return rows.length ? [{ key: 'flows', rows }] : []
})
const none = computed(() => !(onMap.value ? model.value.screens.size : model.value.flows.length))
const what = computed(() => (onMap.value ? 'screens' : 'flows'))
const selected = computed(() => (onMap.value && state.selected ? model.value.screens.get(state.selected) : undefined))

// What was picked on the canvas is in sight in the list too.
const reveal = () => nextTick(() => document.querySelector('[data-slot=sidebar] [data-active]')?.scrollIntoView({ block: 'nearest' }))
onMounted(reveal)
watch([() => state.selected, () => state.view, () => props.loading], reveal)
</script>

<template>
	<div v-if="loading" class="flex flex-col gap-3 px-4.5 pt-2" aria-hidden="true">
		<Skeleton v-for="w in [60, 78, 52, 70, 64, 44]" :key="w" class="h-4 rounded-4" :style="{ width: `${w}%` }" />
	</div>
	<template v-else>
		<div v-if="!none" class="px-2.5 pb-2.5">
			<TextInput v-model="state.query[state.view]" data-search :placeholder="`Search ${what}`" :aria-label="`Search ${what}`">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
		</div>
		<ScrollArea class="min-h-0 flex-1" viewport-class="px-2.5 pb-6">
			<PanelList :sections="sections" :none="none" :no-match="`No ${what} match`" :query="state.query[state.view]" @pick="(key) => (onMap ? pickScreen(key) : pickFlow(key))" />
		</ScrollArea>
		<ConnectionsPanel v-if="selected" :id="selected.id" :name="selected.name" />
	</template>
</template>
