<script setup lang="ts">
// The count button on the annotate bar: how many notes or tweaks are waiting, beside the tool's own icon. Pressed while
// its list is open. Every note sent: the count gives way to a small check. Only labels in the list: the icon alone.
import { Button, Tooltip } from 'frappe-ui'

defineProps<{ tool: 'note' | 'tweak'; unsent: number; sent: boolean; open: boolean; label: string }>()
defineEmits<{ click: [] }>()
</script>

<template>
	<Tooltip :text="label" :hover-delay="600">
		<Button :variant="open ? 'subtle' : 'ghost'" :aria-label="label" :aria-expanded="open" @click="$emit('click')">
			<span class="flex items-center gap-1.5">
				<span class="size-4 shrink-0" :class="tool === 'tweak' ? 'lucide-paintbrush' : 'lucide-sticky-note'" aria-hidden="true" />
				<span v-if="unsent" class="text-base tabular-nums">{{ unsent }}</span>
				<span v-else-if="sent" class="lucide-check size-3.5 shrink-0 text-ink-gray-6" aria-hidden="true" />
			</span>
		</Button>
	</Tooltip>
</template>
