<script setup lang="ts">
// What the selected screen connects to, under the list of screens: the map draws no line for a link that is not in its tree.
import { computed } from 'vue'
import { SidebarItem } from 'frappe-ui'
import { pickScreen } from './camera'
import { connectionsOf, pickFlow, setView } from './store'
import TruncText from './TruncText.vue'

const props = defineProps<{ id: string; name: string }>()

function openFlow(id: string) {
	// In this order: a flow picked while the map is on show lets go of the screen.
	setView('flows')
	pickFlow(id)
}
const groups = computed(() => {
	const c = connectionsOf(props.id)
	return [
		{ label: 'Leads to', none: 'Leads nowhere', rows: c.leadsTo, pick: pickScreen },
		{ label: 'Reached from', none: 'Not linked', rows: c.reachedFrom, pick: pickScreen },
		{ label: 'In flows', none: 'Not in any flow', rows: c.flows, pick: openFlow },
	]
})
</script>

<template>
	<section aria-label="Connections" class="max-h-[45%] min-h-0 shrink-0 overflow-y-auto border-t border-outline-gray-2 px-2.5 py-3">
		<TruncText :text="name" class="px-2 text-sm font-medium text-ink-gray-8" />
		<div v-for="g in groups" :key="g.label" class="mt-3">
			<div class="flex h-6 items-center justify-between px-2 text-xs font-medium text-ink-gray-5">
				<span>{{ g.label }}</span>
				<span class="tabular-nums">{{ g.rows.length }}</span>
			</div>
			<div v-if="g.rows.length" class="mt-1 flex flex-col gap-0.5">
				<SidebarItem v-for="r in g.rows" :key="r.id" :label="r.name" @click="g.pick(r.id)">
					<TruncText :text="r.name" side="right" class="-ml-2 min-w-0 flex-1 pr-2 text-sm leading-5 text-ink-gray-8" />
				</SidebarItem>
			</div>
			<p v-else class="mt-1 px-2 text-sm leading-5 text-ink-gray-5">{{ g.none }}</p>
		</div>
	</section>
</template>
