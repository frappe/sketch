<script setup lang="ts">
// The three dots over a tile's top right corner, outside the page and at their own size on screen. There is one of them: it
// goes to the tile that is under the pointer, or has the keyboard, or is selected, and stays while its menu is open. A tile
// too small to hold it has none; a right click has the same menu at any size.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Button, Dropdown } from 'frappe-ui'
import { follow, layout, vSized } from './camera'
import { tileItems } from './menu'
import { stateAt } from './model'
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
const page = computed(() => (key.value ? layout.value?.tiles.get(key.value)?.body : undefined))
const row = computed(() => layout.value?.flow?.row.get(key.value ?? '') ?? 0)

// A newer recording can take the tile away under its open menu.
watch(layout, (l) => held.value && !l?.tiles.has(held.value) && (open.value = false))

const scale = ref(1)
const room = computed(() => (page.value?.w ?? 0) * scale.value >= LEAST)
const stop = follow((k) => {
	// Only told when it matters, so a zoom does not draw this again at every step.
	const w = page.value?.w ?? 0
	if (w * k >= LEAST !== w * scale.value >= LEAST) scale.value = k
})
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
		v-sized="(k) => ({ transform: `scale(${1 / k})` })"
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
