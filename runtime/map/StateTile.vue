<script setup lang="ts">
// One state of a screen: its page and its name, or a dashed place for one that is asked for and not built yet.
import { computed } from 'vue'
import { Skeleton } from 'frappe-ui'
import { undoAsk } from './ask'
import { sharp } from './camera'
import type { Placed } from './layout'
import { openPrototype } from './menu'
import { pending, type StateLine, type StateTile } from './model'
import { picUrl } from './recording'
import EmptyTile from './EmptyTile.vue'
import Pic from './Pic.vue'
import TileBox from './TileBox.vue'
import TruncText from './TruncText.vue'

const props = defineProps<{ line: StateLine; tile: StateTile; at: Placed; above: boolean }>()

const has = computed(() => !!picUrl(props.tile.pic, 's'))
const label = computed(() => `${props.line.title}, ${props.tile.of ? `${props.tile.of}: ` : ''}${props.tile.name}${props.tile.note ? ', asked for' : ''}`)
</script>

<template>
	<TileBox :id="tile.key" :at="at" :label="label" :above="above" :dashed="!!tile.note">
		<EmptyTile v-if="tile.note" :at="at.body" title="Asked for" text="Tell your agent to apply your notes." action="Undo" icon="lucide-undo-2" @act="undoAsk(tile.note)" />
		<Pic v-else-if="has" :pic="tile.pic" :name="tile.name" :sharp="sharp.has(tile.key)" />
		<Skeleton v-else-if="pending" class="absolute inset-0 !rounded-none" />
		<template v-else>
			<div class="absolute inset-0" style="background: var(--canvas-2)" />
			<EmptyTile :at="at.body" title="No picture" :text="tile.why" action="Open" icon="lucide-arrow-up-right" @act="openPrototype(tile.key)" />
		</template>
		<template #words="{ on }">
			<TruncText :text="tile.name" class="min-w-0 leading-[1.35]" :class="above ? 'text-ink-gray-8' : on ? 'text-ink-gray-9' : 'text-ink-gray-6 group-hover:text-ink-gray-9'" />
			<TruncText v-if="tile.of" :text="`· ${tile.of}`" class="-ml-0.5 min-w-0 shrink-[9999] font-normal leading-[1.35] text-ink-gray-5" />
		</template>
	</TileBox>
</template>
