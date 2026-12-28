<script setup lang="ts">
// The tools at the foot of the canvas: look around, comment, and for the people with an agent, leave it a note. Someone who
// is not signed in is offered to sign in. With one tool there is no bar.
import { computed } from 'vue'
import { Button, KeyboardShortcut, Tooltip } from 'frappe-ui'
import { hasUnreadThreads } from '../shell/badges'
import { boot } from './boot'
import { layout } from './camera'
import { bar } from './look'
import { RAIL_W, centred, narrow, state } from './store'
import { pickTool, signIn, toolsFor } from './talk'

const TOOLS = {
	select: { label: 'Select', icon: 'lucide-mouse-pointer-2', combo: 'V' },
	comment: { label: 'Comment', icon: 'lucide-message-circle', combo: 'C' },
	note: { label: 'Note', icon: 'lucide-sticky-note', combo: 'N' },
}
// On a phone the zoom needs the room beside it, so it starts at the rail.
const place = computed(() => (narrow.value ? { left: `${RAIL_W + 12}px` } : centred.value))
const empty = computed(() => !layout.value?.tiles.size)
const unread = computed(() => hasUnreadThreads())
</script>

<template>
	<div v-if="toolsFor.length > 1" class="absolute bottom-4 z-20 flex items-center gap-1 p-1" :class="bar" :style="place" role="toolbar" aria-label="Tools">
		<Tooltip v-for="t in toolsFor" :key="t">
			<span class="relative inline-flex">
				<Button
					:variant="state.tool === t ? 'subtle' : 'ghost'"
					:icon="TOOLS[t].icon"
					:aria-label="t === 'comment' && unread ? 'Comment, unread comments' : TOOLS[t].label"
					:aria-pressed="state.tool === t"
					:disabled="empty && t !== 'select'"
					@click="pickTool(t)"
				/>
				<span v-if="t === 'comment' && unread" class="pointer-events-none absolute right-0.5 top-0.5 size-1.5 rounded-full bg-surface-blue-6" aria-hidden="true" />
			</span>
			<template #content><span class="flex items-center gap-2">{{ TOOLS[t].label }} <KeyboardShortcut :combo="TOOLS[t].combo" /></span></template>
		</Tooltip>
	</div>
	<div v-else-if="boot.sign_in" class="absolute bottom-4 z-20 p-1" :class="bar" :style="place">
		<Button variant="ghost" icon-left="lucide-message-circle" :label="narrow ? 'Sign in' : 'Sign in to comment'" aria-label="Sign in to comment" @click="signIn" />
	</div>
</template>
