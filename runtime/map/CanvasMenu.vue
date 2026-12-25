<script setup lang="ts">
// The menu at the pointer: a right click, a long press or the menu key, on a tile or beside them. frappe-ui's ContextMenu
// listens to one element of its own, and wrapping the canvas in it would draw every tile again with it. So the canvas says
// where, and this hands it on to an element with no size.
import { nextTick, ref, shallowRef } from 'vue'
import { ContextMenu, type DropdownOptions } from 'frappe-ui'
import { canvasItems, tileItems } from './menu'

const trigger = ref<HTMLElement>()
const open = ref(false)
const options = shallowRef<DropdownOptions>([])
async function openAt(clientX: number, clientY: number, key: string | null) {
	options.value = key ? tileItems(key) : canvasItems()
	await nextTick()
	trigger.value?.dispatchEvent(new MouseEvent('contextmenu', { cancelable: true, clientX, clientY }))
}
defineExpose({ openAt })
</script>

<template>
	<ContextMenu v-model:open="open" :options="options">
		<span ref="trigger" class="pointer-events-none absolute left-0 top-0 size-0" aria-hidden="true" />
	</ContextMenu>
</template>
