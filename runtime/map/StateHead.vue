<script setup lang="ts">
// The name of a screen over its states in the overview, with how many it has; it opens them on their own. The "+" beside it asks
// for one more. An option of a set with states of its own has a line, and a name, too.
import { computed, ref } from 'vue'
import { Button, Dropdown, Tooltip } from 'frappe-ui'
import { askFor, askableOn } from './ask'
import { tabStop, vSized, view } from './camera'
import { FOOT } from './grid'
import type { Row } from './layout'
import { stateScreenOf, statesText, type StateLine } from './model'
import { pickStates, state } from './store'
import TruncText from './TruncText.vue'

const props = defineProps<{ line: StateLine; at: Row; openK: number; over: boolean }>()

const id = computed(() => props.line.screen.id)
const info = computed(() => (props.line.option ? null : stateScreenOf(id.value)))
const text = computed(() => (info.value ? statesText(info.value) : ''))
// The keyboard comes to the names beside the tile it is on, not to every one on the canvas.
const near = computed(() => props.line.tiles.some((t) => t.key === tabStop.value))
const tab = computed(() => (near.value ? 0 : -1))
// Shown under the pointer and for the keyboard; always where there is no pointer to hover with.
const touch = matchMedia('(hover: none)').matches
const open = ref(false)
const focused = ref(false)
const can = computed(() => view.counts && state.tool === 'select' && !props.line.option && askableOn(id.value).length > 0)
const shown = computed(() => touch || props.over || focused.value || open.value || near.value)
const more = computed(() => (open.value ? askableOn(id.value).map((name) => ({ label: name, onClick: () => askFor(id.value, name) })) : []))

const sized = (k: number) => {
	const size = Math.min(1, Math.max(11 / 13, k / props.openK)) / k
	return { width: `${props.at.w / size}px`, transform: `translateY(calc(-100% - ${Math.min(FOOT.screen / props.openK, FOOT.screen / k)}px)) scale(${size})` }
}
</script>

<template>
	<div
		v-sized="sized"
		:data-head-of="line.tiles[0]?.key"
		class="absolute flex origin-bottom-left items-center gap-1.5 text-sm leading-[1.35]"
		:style="{ left: `${at.x}px`, top: `${at.y}px` }"
		@focusin="focused = ($event.target as HTMLElement).matches(':focus-visible')"
		@focusout="focused = false"
	>
		<Tooltip :text="text" :disabled="!info || info.count < 2">
			<button
				type="button"
				data-no-pan
				class="flex min-w-0 items-center gap-1.5 rounded-1 outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4"
				:tabindex="tab"
				:aria-label="`${line.title}. ${text} Open its states`"
				@click="pickStates(id)"
			>
				<TruncText :text="line.title" class="font-medium text-ink-gray-8 underline-offset-[3px] hover:text-ink-gray-9 hover:underline" />
				<span v-if="info && info.count > 1 && view.counts" class="shrink-0 tabular-nums text-ink-gray-5">{{ info.count }}</span>
			</button>
		</Tooltip>
		<div v-if="can" data-no-pan class="-my-1 flex shrink-0 transition-opacity duration-150" :class="shown ? '' : 'opacity-0'">
			<Dropdown v-model:open="open" :options="more" align="start">
				<span class="inline-flex">
					<Tooltip text="Ask for a state"><Button variant="ghost" size="xs" icon="lucide-plus" :aria-label="`Ask for a state of ${line.title}`" :tabindex="tab" /></Tooltip>
				</span>
			</Dropdown>
		</div>
	</div>
</template>
