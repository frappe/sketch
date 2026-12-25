<script setup lang="ts">
// The map on its way: a few empty tiles where the first ones will be. A map that is there within 300ms shows none.
import { Skeleton } from 'frappe-ui'
import { centred } from './store'
</script>

<template>
	<div class="late pointer-events-none absolute inset-y-0 flex w-[min(720px,calc(100%-82px))] flex-col items-center justify-center gap-12" :style="centred" role="status" aria-label="Loading the map">
		<Skeleton class="aspect-[16/10] w-[28%] rounded-4" />
		<div class="grid w-full grid-cols-3 gap-x-[8%] gap-y-8">
			<Skeleton v-for="n in 6" :key="n" class="aspect-[16/10] rounded-4" />
		</div>
	</div>
</template>

<style scoped>
.late {
	animation: late 150ms ease-out 300ms backwards;
}
@keyframes late {
	from {
		opacity: 0;
	}
}
</style>
