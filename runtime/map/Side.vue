<script setup lang="ts">
// The rail and its panel: one card that floats over the canvas on a computer, and a bar with a sheet beside it on a phone. At
// the foot of the rail are the lists of comments, notes and tweaks, which leave the canvas as it is.
import { computed, onMounted, ref } from 'vue'
import { useElementSize } from '@vueuse/core'
import { Button, Sidebar, SidebarRail, SidebarRailItem, Tooltip } from 'frappe-ui'
import SketchLogo from '../../frontend/src/components/SketchLogo.vue'
import { notes } from '../shell/annotate'
import { hasUnreadThreads } from '../shell/badges'
import { openCount } from '../shell/comments'
import { tweakCount } from '../shell/tweaks'
import { boot, canComment, canEdit, canNote, prototypeUrl } from './boot'
import { dark, surface } from './look'
import { recording, retry, retrying, status } from './recording'
import { CARD_INSET, PANEL_W, backPath, narrow, openView, setPanel, sheetOpen, state, type Talk, type View } from './store'
import { openTalk } from './talk'
import SidePanel from './SidePanel.vue'
import TruncText from './TruncText.vue'

defineProps<{ loading: boolean }>()

const views: { key: View; label: string; icon: string }[] = [
	{ key: 'screens', label: 'Screens', icon: 'lucide-layout-grid' },
	{ key: 'flows', label: 'User flows', icon: 'lucide-route' },
	{ key: 'variants', label: 'Variants', icon: 'lucide-columns-2' },
	{ key: 'states', label: 'States', icon: 'lucide-layers' },
]
const unread = computed(() => hasUnreadThreads())
const talks = computed<{ key: Exclude<Talk, ''>; label: string; icon: string; count: number }[]>(() => [
	...(canComment ? [{ key: 'comments' as const, label: 'Comments', icon: 'lucide-message-circle', count: openCount.value }] : []),
	...(canNote ? [{ key: 'notes' as const, label: 'Notes', icon: 'lucide-sticky-note', count: notes.value.length }, { key: 'tweaks' as const, label: 'Tweaks', icon: 'lucide-paintbrush', count: tweakCount.value }] : []),
])
const ITEM = 28
const GAP = 12
const list = ref<HTMLElement>()
const { height } = useElementSize(list)
// Where the bar beside the button that is on stands: the views from the top, the lists from the foot.
const barY = computed(() => {
	const talk = talks.value.findIndex((t) => t.key === state.talk)
	return talk < 0 ? views.findIndex((v) => v.key === state.view) * (ITEM + GAP) : height.value - ITEM - (talks.value.length - 1 - talk) * (ITEM + GAP)
})
// Nothing glides on the first paint.
const ready = ref(false)
onMounted(() => requestAnimationFrame(() => requestAnimationFrame(() => (ready.value = true))))

const talk = computed(() => talks.value.find((t) => t.key === state.talk))
const back = computed(() => prototypeUrl(backPath.value))
const closeLabel = computed(() => (narrow.value ? 'Close panel' : 'Collapse panel'))
const failed = computed(() => status.value.state === 'failed' && !status.value.recording && !!recording.value)
const surfaceOver = computed(() => (dark.value ? '!bg-surface-gray-1' : '!bg-surface-base'))
// Very light in light. In dark the outline does the work, so the shadow is only a trace.
const shadow = computed(() => (dark.value ? '0 1px 3px rgb(0 0 0 / 0.15)' : '0 1px 3px rgb(0 0 0 / 0.06), 0 4px 16px rgb(0 0 0 / 0.04)'))
</script>

<template>
	<div
		class="absolute flex"
		:class="[surface, narrow ? ['inset-y-0 left-0', sheetOpen ? 'right-0 z-30' : 'z-20 border-r border-outline-gray-2'] : 'z-20 overflow-hidden rounded-[10px] border border-outline-gray-2']"
		:style="narrow ? undefined : { top: `${CARD_INSET}px`, bottom: `${CARD_INSET}px`, left: `${CARD_INSET}px`, boxShadow: shadow }"
	>
		<div class="flex shrink-0 border-outline-gray-2" :class="state.panelOpen ? 'border-r' : ''">
			<SidebarRail :class="surfaceOver">
				<SidebarRailItem label="Back to prototype" variant="ghost" :href="back">
					<SketchLogo class="size-7" />
				</SidebarRailItem>
				<div ref="list" class="relative mb-1 mt-6 flex min-h-0 flex-1 flex-col items-center" :style="{ gap: `${GAP}px` }">
					<SidebarRailItem
						v-for="v in views"
						:key="v.key"
						:label="v.label"
						:active="state.view === v.key && !state.talk"
						:description="state.view === v.key && !state.talk && !state.panelOpen ? 'Show panel' : undefined"
						:aria-expanded="state.view === v.key && !state.talk ? state.panelOpen : undefined"
						class="!duration-[120ms] [&>[data-slot=sidebar-rail-item-indicator]]:hidden"
						@click="openView(v.key)"
					>
						<span class="size-4" :class="v.icon" aria-hidden="true" />
					</SidebarRailItem>
					<SidebarRailItem
						v-for="(t, i) in talks"
						:key="t.key"
						:label="t.label"
						:active="state.talk === t.key"
						:description="state.talk === t.key && !state.panelOpen ? 'Show panel' : undefined"
						:aria-label="[t.label, t.count || '', t.key === 'comments' && unread ? 'unread' : ''].filter(Boolean).join(', ')"
						:aria-expanded="state.talk === t.key ? state.panelOpen : undefined"
						class="!duration-[120ms] [&>[data-slot=sidebar-rail-item-indicator]]:hidden"
						:class="i ? '' : 'mt-auto'"
						@click="openTalk(t.key)"
					>
						<span class="size-4" :class="t.icon" aria-hidden="true" />
						<span v-if="t.key === 'comments' && unread" class="absolute right-0.5 top-0.5 size-1.5 rounded-full bg-surface-blue-6" aria-hidden="true" />
					</SidebarRailItem>
					<!-- Only this bar travels, so a change of view reads as a move. The icons stay where they are. -->
					<span
						class="pointer-events-none absolute -left-[11px] top-0 h-7 w-1 rounded-r-4 bg-surface-gray-8"
						:class="ready ? 'transition-transform duration-[180ms] ease-out motion-reduce:transition-none' : ''"
						:style="{ transform: `translateY(${barY}px)` }"
						aria-hidden="true"
					/>
				</div>
			</SidebarRail>
		</div>

		<!-- Collapsed, its width goes to 0 and nothing in it can be reached. -->
		<div
			v-if="!narrow || state.panelOpen"
			class="overflow-hidden"
			:class="[narrow ? 'min-w-0 flex-1' : 'shrink-0', ready && !narrow ? 'transition-[width] duration-[180ms] ease-out motion-reduce:transition-none' : '']"
			:style="narrow ? undefined : { width: state.panelOpen ? `${PANEL_W}px` : '0px' }"
			:inert="!state.panelOpen"
		>
			<Sidebar :collapsible="false" :width="narrow ? '100%' : `${PANEL_W}px`" :class="[narrow ? 'min-w-0' : '', surfaceOver]" aria-label="Canvas">
				<header class="flex h-12 shrink-0 items-center gap-1 pl-2.5 pr-3">
					<Tooltip text="Back to prototype" side="bottom">
						<Button variant="ghost" icon="lucide-arrow-left" aria-label="Back to prototype" class="shrink-0 !text-ink-gray-5 hover:!text-ink-gray-8" :href="back" target="_self" />
					</Tooltip>
					<div class="min-w-0 flex-1">
						<TruncText :text="boot.title" side="bottom" class="text-base-medium leading-tight text-ink-gray-8" />
						<!-- The list that is open says what it is, and how many there are; the views say it on the rail. -->
						<p v-if="talk" class="truncate text-xs text-ink-gray-5">{{ talk.label }}{{ talk.count ? ` · ${talk.count}` : '' }}</p>
						<p v-else-if="recording && status.recording" role="status" class="truncate text-xs text-ink-gray-5">Updating the canvas…</p>
					</div>
					<Tooltip :text="closeLabel" side="bottom">
						<Button variant="ghost" :icon="narrow ? 'lucide-x' : 'lucide-panel-left-close'" :aria-label="closeLabel" class="shrink-0 !text-ink-gray-5 hover:!text-ink-gray-8" @click="setPanel(false)" />
					</Tooltip>
				</header>
				<div v-if="failed" role="status" class="mx-2.5 mb-2.5 rounded-4 bg-surface-gray-2 px-2.5 py-2 text-sm leading-5 text-ink-gray-6">
					Could not update. Showing the last canvas.
					<Button v-if="canEdit" class="-ml-2 mt-0.5" size="sm" variant="ghost" label="Try again" :loading="retrying" @click="retry" />
				</div>
				<SidePanel :loading="loading" />
			</Sidebar>
		</div>
	</div>
</template>
