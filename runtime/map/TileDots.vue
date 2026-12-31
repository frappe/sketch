<script setup lang="ts">
// The three dots over a tile's top right corner, outside the page and at their own size on screen. There is one of them: it
// goes to the tile that is under the pointer, or has the keyboard, or is selected, and stays while its menu is open. A tile
// too small to hold it has none; a right click has the same menu at any size.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Button, Dropdown } from 'frappe-ui'
import { follow, layout, vSized } from './camera'
import { tileItems } from './menu'
import { stateAt } from './model'
import { nameRoom } from './layout'
import { state, tileInfo } from './store'

const LEAST = 120

const open = ref(false)
const held = ref<string | null>(null)
watch(open, (on) => (held.value = on ? key.value : null), { flush: 'sync' })
// The way from a tile to its dots can pass over the canvas: they wait a moment before they go.
const left = ref<string | null>(null)
let timer: ReturnType<typeof setTimeout>
watch(
	() => state.hovered,
	(now, was) => {
		clearTimeout(timer)
		left.value = now ? null : was
		if (!now) timer = setTimeout(() => (left.value = null), 250)
	},
	{ flush: 'sync' },
)
// The place of a state that is asked for has its one button in the middle.
const has = (k: string | null) => !!k && !!layout.value?.tiles.has(k) && !(state.view === 'states' && stateAt(k)?.tile.note)
const key = computed(() => held.value ?? [state.hovered ?? left.value, state.focused, state.selected].find(has) ?? null)
const tile = computed(() => (key.value ? layout.value?.tiles.get(key.value) : undefined))
const page = computed(() => tile.value?.body)
const row = computed(() => layout.value?.flow?.row.get(key.value ?? '') ?? 0)

// A newer recording can take the tile away under its open menu.
watch(layout, (l) => held.value && !l?.tiles.has(held.value) && (open.value = false))

const scale = ref(1)
// Half a pixel for what the layout is off by.
const fits = (k: number) => (tile.value?.cell.w ?? 0) * k >= LEAST - 0.5
const room = computed(() => fits(scale.value))
const stop = follow((k) => {
	// Only told when it matters, so a zoom does not draw this again at every step.
	if (fits(k) !== fits(scale.value)) scale.value = k
})
// Over a small option, at the end of its name.
const place = (k: number) => {
	const over = !!layout.value?.wrap && !layout.value.wrap.overview
	return { transform: `scale(${1 / k}) translateX(${over ? nameRoom(tile.value!, k, true) - page.value!.w * k : 0}px)` }
}
onBeforeUnmount(() => {
	stop()
	clearTimeout(timer)
})
</script>

<template>
	<div
		v-if="page && (room || open)"
		data-tile-menu
		data-no-pan
		v-sized="place"
		class="absolute z-[5] size-0 origin-top-left"
		:style="{ left: `${page.x + page.w}px`, top: row ? `calc(${row} * var(--pitch))` : `${page.y}px` }"
	>
		<div class="absolute bottom-0 right-0 pb-0.5">
			<Dropdown v-model:open="open" :options="open && key ? tileItems(key) : []" side="bottom" align="start">
				<Button variant="ghost" size="xs" icon="lucide-more-horizontal" :aria-label="`More for ${tileInfo(key)?.where ?? ''}`" />
			</Dropdown>
		</div>
	</div>
</template>
