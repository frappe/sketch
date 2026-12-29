<script setup lang="ts">
// One option of a set of variants: its page, or the part of it the set is, and its name. Which one is the default, which are
// new to this person, and whose a teammate's option is stand beside the name.
import { computed } from 'vue'
import { Badge, Skeleton } from 'frappe-ui'
import type { SetOption } from '../record/types'
import { badges } from '../shell/badges'
import { nameOf } from '../shell/comments'
import { sharp } from './camera'
import type { Placed } from './layout'
import { openPrototype } from './menu'
import { originOf, pending, pictureOf, shownOf, type MapSet } from './model'
import { busyTile } from './actions'
import { picUrl } from './recording'
import { narrow } from './store'
import EmptyTile from './EmptyTile.vue'
import Pic from './Pic.vue'
import TileBox from './TileBox.vue'
import TruncText from './TruncText.vue'

const props = defineProps<{ set: MapSet; option: SetOption; at: Placed; above: boolean; fade?: number }>()

const has = computed(() => !!picUrl(props.option.pic, 's'))
const part = computed(() => (props.set.isPart ? shownOf(props.set, props.option) : undefined))
// Its corners, as large as it is drawn.
const card = computed(() => (has.value && part.value ? props.option.card?.map((r) => (r * props.at.body.w) / part.value!.w) : undefined))
const isNew = computed(() => !!props.option.author && !!badges.fresh[props.option.value] && !badges.clicked[props.option.value])
const from = computed(() => originOf(props.set.options, props.option)?.label)
const by = computed(() => (props.option.author ? nameOf(props.option.author) : ''))
const label = computed(() => [`${props.set.name} › ${props.option.label}`, props.option.isDefault && 'default', isNew.value && 'new', by.value && `by ${by.value}`].filter(Boolean).join(', '))
</script>

<template>
	<TileBox :id="option.pic" :at="at" :label="label" :above="above" :fade="fade" :card="card">
		<Pic v-if="has" :pic="option.pic" :name="option.label" :part="part" :sheet="option.part && pictureOf(set, option)" :card="!!card" :sharp="sharp.has(option.pic)" />
		<Skeleton v-else-if="pending" class="absolute inset-0 !rounded-none" />
		<template v-else>
			<div class="absolute inset-0" style="background: var(--canvas-2)" />
			<EmptyTile :at="at.body" title="No picture" :text="option.why" action="Open" icon="lucide-arrow-up-right" @act="openPrototype(option.pic)" />
		</template>
		<div v-if="busyTile === option.pic" class="absolute inset-0 animate-pulse bg-surface-gray-5 opacity-30 [border-radius:inherit]" />
		<template #words="{ on }">
			<TruncText
				:text="option.label"
				:more="from && `from ${from}`"
				class="min-w-0 leading-[1.35]"
				:class="above ? 'text-ink-gray-8' : on ? 'text-ink-gray-9' : 'text-ink-gray-6 group-hover:text-ink-gray-9'"
			/>
			<!-- A narrow window has no room for the tree (branches.ts). -->
			<span v-if="narrow && from && above" class="min-w-0 shrink-[9999] truncate text-sm font-normal leading-[1.35] text-ink-gray-5">from {{ from }}</span>
			<Badge v-if="option.isDefault" class="shrink-0" variant="subtle" size="sm" label="Default" style="background: var(--canvas-3)" />
			<Badge v-if="isNew" class="shrink-0" variant="subtle" size="sm" theme="blue" label="New" />
			<TruncText v-if="by" :text="by" class="ml-auto min-w-0 shrink-[9999] text-xs font-normal leading-[1.35] text-ink-gray-5" />
		</template>
	</TileBox>
</template>
