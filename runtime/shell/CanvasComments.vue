<script setup lang="ts">
// The Canvas's comments: search and the ⋯ menu, then the same list the live page shows.
import { Button, TextInput } from 'frappe-ui'
import { query, type Thread } from './comments'
import CommentsList from './CommentsList.vue'
import ResolvedMenu from './ResolvedMenu.vue'

defineProps<{ width: string }>()
const emit = defineEmits<{ choose: [thread: Thread, el: HTMLElement] }>()
</script>

<template>
	<div class="flex min-h-0 flex-col">
		<div class="flex items-center gap-1">
			<TextInput v-model="query" class="min-w-0 flex-1 [&_input]:focus:ring-outline-gray-3" placeholder="Search" aria-label="Search comments by text or name" autocomplete="off">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				<template #suffix>
					<Button v-if="query" class="-mr-[5px]" variant="ghost" size="xs" icon="lucide-x" aria-label="Clear search" @click="query = ''" />
				</template>
			</TextInput>
			<ResolvedMenu />
		</div>
		<CommentsList class="!mt-2.5" :width="width" max="100%" @choose="(t, el) => emit('choose', t, el)" />
	</div>
</template>
