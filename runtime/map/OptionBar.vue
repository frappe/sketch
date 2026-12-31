<script setup lang="ts">
// The bar for the option that is selected: look at it beside another, or make it the default. With two selected, or one
// still to pick, it says so and offers only that. The name of the option stands by its tile, not here, where it would read as
// a third button.
import { computed } from 'vue'
import { Button, Tooltip } from 'frappe-ui'
import { boot } from './boot'
import { compareFrom, openCompare } from './compare'
import { bar } from './look'
import { openPrototype } from './menu'
import { optionAt } from './model'
import { busyTile } from './actions'
import { canMakeDefault, setDefault } from './options'
import { centred, inset, narrow, selectTile, state } from './store'
import { toolsFor } from './talk'

const at = computed(() => (state.view === 'variants' && state.tool === 'select' && !state.compare ? optionAt(state.selected) : undefined))
// Over the tools or the way to sign in, or in their place when there are none.
const bottom = computed(() => (toolsFor.value.length > 1 || boot.sign_in || narrow.value ? '62px' : '16px'))
</script>

<template>
	<div
		v-if="at"
		class="absolute z-20 flex items-center gap-1 p-1"
		:class="[bar, (state.picking || state.second) && 'pl-3']"
		:style="[centred, { bottom, maxWidth: `calc(100% - ${inset + 24}px)` }]"
		role="toolbar"
		:aria-label="at.option.label"
	>
		<template v-if="state.picking">
			<span class="min-w-0 truncate pr-2 text-base text-ink-gray-7" role="status">{{ narrow ? 'Tap another option' : 'Click another option to compare' }}</span>
			<Button class="shrink-0" variant="ghost" label="Cancel" @click="state.picking = false" />
		</template>
		<template v-else-if="state.second">
			<span class="shrink-0 whitespace-nowrap pr-2 text-base-medium text-ink-gray-8" role="status">2 selected</span>
			<Button class="shrink-0" variant="subtle" label="Compare" @click="openCompare(at.option.pic, state.second)" />
			<Tooltip text="Clear"><Button class="shrink-0" variant="ghost" icon="lucide-x" aria-label="Clear" @click="selectTile(null)" /></Tooltip>
		</template>
		<template v-else>
			<Button class="shrink-0" variant="ghost" label="Open" @click="openPrototype(at.option.pic)" />
			<Button v-if="at.set.options.length > 1" class="shrink-0" variant="ghost" label="Compare" @click="compareFrom(at.option.pic)" />
			<Button v-if="canMakeDefault(at.option.pic)" class="ml-1 shrink-0" variant="subtle" label="Make default" :loading="busyTile === at.option.pic" @click="setDefault(at.option.pic)" />
		</template>
	</div>
</template>
