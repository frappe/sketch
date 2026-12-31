<script setup lang="ts">
// A text cut at one line (or two), with all of it in a tooltip, but only when it is cut. That is measured when the pointer
// comes to it: a canvas has hundreds of these, and they change size as it zooms. Classes go on the text itself: the tooltip
// drops them. `more`: a line of its own in the tooltip, which then shows either way.
import { ref } from 'vue'
import { Tooltip } from 'frappe-ui'

defineOptions({ inheritAttrs: false })
const props = defineProps<{ text: string; prefix?: string; side?: 'top' | 'right' | 'bottom' | 'left'; lines?: 2; more?: string }>()

const cut = ref(false)
function measure(e: PointerEvent) {
	const el = e.currentTarget as HTMLElement
	cut.value = props.lines ? el.scrollHeight > el.clientHeight + 1 : el.scrollWidth > el.clientWidth + 1
}
</script>

<template>
	<Tooltip :disabled="!cut && !more" :side="side ?? 'top'">
		<span v-bind="$attrs" @pointerenter="measure" class="[overflow-wrap:anywhere]" :class="lines ? 'line-clamp-2' : 'block truncate'"><span v-if="prefix" class="text-ink-gray-5">{{ prefix }}</span>{{ text }}</span>
		<template #content><span class="block max-w-xs [overflow-wrap:anywhere]">{{ prefix }}{{ text }}<span v-if="more" class="block" :class="text ? 'opacity-70' : ''">{{ more }}</span></span></template>
	</Tooltip>
</template>
