<script setup lang="ts">
// What a tile says when it has no picture: why, as far as there is room, and what to do about it. The words and the button
// keep their size on screen. A press on the button is not a press on the tile.
import { onBeforeUnmount, ref } from 'vue'
import { Button, Tooltip } from 'frappe-ui'
import { follow, vSized } from './camera'
import type { Rect } from './layout'

const props = defineProps<{ at: Rect; title: string; text?: string; action: string; icon: string }>()
defineEmits<{ act: [] }>()

// Told when the answer changes, so nothing is drawn while the canvas zooms.
const room = ref<'none' | 'icon' | 'button' | 'words'>('words')
const stop = follow((k) => {
	const [w, h] = [props.at.w * k, props.at.h * k]
	const now = w < 44 || h < 36 ? 'none' : w < 120 || h < 76 ? 'icon' : w < 200 || h < 118 ? 'button' : 'words'
	if (now !== room.value) room.value = now
})
onBeforeUnmount(stop)
const sized = (k: number) => ({ width: `${props.at.w * k - 16}px`, transform: `translate(-50%, -50%) scale(${1 / k})` })
</script>

<template>
	<div v-if="room !== 'none'" v-sized="sized" class="absolute left-1/2 top-1/2 flex flex-col items-center justify-center gap-1.5 text-center">
		<template v-if="room !== 'icon'">
			<Tooltip :text="text" :disabled="!text || room === 'words'">
				<span class="text-xs leading-[1.35] text-ink-gray-6">{{ title }}</span>
			</Tooltip>
			<p v-if="room === 'words' && text" class="line-clamp-2 max-w-60 text-xs leading-[1.35] text-ink-gray-5 [overflow-wrap:anywhere]" :title="text">{{ text }}</p>
		</template>
		<div data-no-pan @click.stop @dblclick.stop>
			<Tooltip v-if="room === 'icon'">
				<Button variant="ghost" size="sm" :icon="icon" :tabindex="-1" :aria-label="action" @click="$emit('act')" />
				<template #content><span class="block max-w-xs">{{ title }}<span v-if="text" class="block opacity-70">{{ text }}</span></span></template>
			</Tooltip>
			<Button v-else variant="subtle" size="sm" :label="action" :tabindex="-1" @click="$emit('act')" />
		</div>
	</div>
</template>
