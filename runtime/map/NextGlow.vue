<script setup lang="ts">
// Where the next step of a flow is pressed, lit on the enlarged page. It breathes three times and then rests, so it is found
// without pulling at the eye for as long as the page is open.
import { Tooltip } from 'frappe-ui'
import type { Spot } from '../record/types'

defineProps<{ at: Spot; scale: number; name: string }>()
defineEmits<{ click: [] }>()
// Round the control, in screen pixels at any size of the page.
const OUT = 3
</script>

<template>
	<div
		class="absolute"
		:style="{ left: `${at.x * scale - OUT}px`, top: `${at.y * scale - OUT}px`, width: `${at.w * scale + OUT * 2}px`, height: `${at.h * scale + OUT * 2}px` }"
	>
		<Tooltip :text="`Next: ${name}`">
			<button type="button" class="next-glow block h-full w-full outline-none" :style="{ borderRadius: `${at.r * scale + OUT}px` }" :aria-label="`Next: ${name}`" @click.stop="$emit('click')" />
		</Tooltip>
	</div>
</template>

<style scoped>
.next-glow {
	/* Sketch's indigo, a step lighter in dark so it is as bright there. */
	--glow: 79 79 228;
	box-shadow: 0 0 0 2px rgb(var(--glow) / 0.55), 0 0 14px 3px rgb(var(--glow) / 0.4);
	animation: next-glow-in 200ms ease-out 160ms backwards, next-glow-breathe 1400ms ease-in-out 360ms 3;
}
:global([data-theme='dark'] .next-glow) {
	--glow: 124 124 247;
}
.next-glow:hover {
	background: rgb(var(--glow) / 0.08);
}
.next-glow:focus-visible {
	box-shadow: 0 0 0 3px rgb(var(--glow)), 0 0 14px 3px rgb(var(--glow) / 0.4);
}
@keyframes next-glow-in {
	from {
		opacity: 0;
	}
}
@keyframes next-glow-breathe {
	50% {
		box-shadow: 0 0 0 4px rgb(var(--glow) / 0.4), 0 0 24px 7px rgb(var(--glow) / 0.42);
	}
}
@media (prefers-reduced-motion: reduce) {
	.next-glow {
		animation: none;
	}
}
</style>
