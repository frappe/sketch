<script setup lang="ts">
// The list behind both panels. A section with a label is a group: it folds when the label is clicked. A section of one row
// with the section's own name is just that row.
import { SidebarItem, Tooltip } from 'frappe-ui'
import { state } from './store'
import TruncText from './TruncText.vue'

// `count`: a number beside the row, and `tip`: what it counts, in words. `dot`: something in it is new to this person, in words.
export type Row = { key: string; label: string; count?: number; tip?: string; dot?: string; active: boolean }
export type Section = { key: string; label?: string; rows: Row[] }

const props = defineProps<{ sections: Section[]; none: boolean; noMatch: string; query: string }>()
defineEmits<{ pick: [key: string] }>()

const bare = (s: Section) => !s.label || (s.rows.length === 1 && s.rows[0].label === s.label)
// A search shows every match, folded or not.
const closed = (s: Section) => !bare(s) && !!state.collapsed[s.key] && !props.query.trim()
// The number's tooltip opens for the keyboard as well: it is no stop of its own, so it is sent the event it listens for.
function onFocus(e: FocusEvent, on: boolean) {
	const [row, button] = [e.currentTarget as HTMLElement, e.target as HTMLElement]
	if (on && !button.matches(':focus-visible')) return
	row.querySelector('[data-count]')?.dispatchEvent(new FocusEvent(on ? 'focus' : 'blur'))
}
// The up and down arrows go from row to row, and from the first one up to the search.
function onArrow(e: KeyboardEvent, by: 1 | -1) {
	const rows = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('.map-row button, button.map-row')].filter((b) => b.offsetParent)
	const at = rows.indexOf((e.target as HTMLElement).closest('button')!)
	if (at < 0) return
	e.preventDefault()
	if (at + by < 0) document.querySelector<HTMLElement>('[data-search] input, input[data-search]')?.focus()
	else rows[at + by]?.focus()
}
</script>

<template>
	<!-- With nothing to list, the canvas says so. -->
	<p v-if="!none && !sections.length" class="px-2 py-8 text-center text-sm text-ink-gray-5">{{ noMatch }}</p>
	<div v-else-if="!none" class="pt-2" @keydown.down="onArrow($event, 1)" @keydown.up="onArrow($event, -1)">
		<template v-for="(s, i) in sections" :key="s.key">
			<div v-if="i" role="separator" class="mx-2 my-3 border-t border-outline-gray-1" />
			<button
				v-if="!bare(s)"
				type="button"
				class="group flex h-6 w-full items-center gap-1 rounded-4 px-2 text-xs font-medium text-ink-gray-5 outline-none hover:text-ink-gray-7 focus-visible:text-ink-gray-8"
				:aria-expanded="!closed(s)"
				@click="state.collapsed[s.key] = !state.collapsed[s.key]"
			>
				<span class="truncate">{{ s.label }}</span>
				<span
					class="lucide-chevron-down size-3 shrink-0 transition-transform"
					:class="closed(s) ? '-rotate-90' : 'opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100'"
					aria-hidden="true"
				/>
			</button>
			<div v-show="!closed(s)" class="flex flex-col gap-0.5" :class="bare(s) ? '' : 'mt-1'">
				<SidebarItem
					v-for="r in s.rows"
					:key="r.key"
					:label="r.label"
					:active="r.active"
					class="map-row"
					:class="r.active ? '!bg-surface-gray-3 !shadow-none' : ''"
					:aria-label="[r.label, r.tip, r.dot].filter(Boolean).join(', ')"
					:data-active="r.active || undefined"
					@click="$emit('pick', r.key)"
					@focusin="onFocus($event, true)"
					@focusout="onFocus($event, false)"
				>
					<TruncText :text="r.label" side="right" class="-ml-2 min-w-0 flex-1 pr-2 text-sm leading-5 text-ink-gray-8" />
					<template v-if="r.count !== undefined" #suffix>
						<span v-if="r.dot" class="mr-1.5 size-1.5 shrink-0 rounded-full bg-surface-blue-6" :title="r.dot" aria-hidden="true" />
						<Tooltip :text="r.tip" side="right">
							<span data-count class="mr-2 text-sm tabular-nums text-ink-gray-4">{{ r.count }}</span>
						</Tooltip>
					</template>
				</SidebarItem>
			</div>
		</template>
	</div>
</template>

<style>
/* The ring of the keyboard goes round the whole row, the number too. */
.map-row:has(:focus-visible) {
	outline: var(--focus-outline-default);
}
.map-row :focus-visible {
	outline: none !important;
}
</style>
