<script setup lang="ts">
// The tweaks, page by page. They are made on the live page, so a row opens there with its element selected.
import { computed } from 'vue'
import { Badge, Button, ScrollArea, Tooltip } from 'frappe-ui'
import type { TweakItem } from '../shared/tweak'
import TweakChanges from '../shell/TweakChanges.vue'
import { removeTweak, tweakItems } from '../shell/tweaks'
import TruncText from './TruncText.vue'

defineEmits<{ choose: [id: string] }>()

const pages = computed(() => {
	const by = new Map<string, TweakItem[]>()
	for (const t of tweakItems.value) by.set(t.route, [...(by.get(t.route) ?? []), t])
	return [...by].map(([route, items]) => ({ route, name: items[0].page, items }))
})
</script>

<template>
	<div v-if="!pages.length" class="px-2 pt-2">
		<p class="text-p-sm font-medium text-ink-gray-8">No tweaks yet</p>
		<p class="mt-0.5 text-p-sm text-ink-gray-5">Open the prototype and pick Tweak to adjust spacing, colour or text.</p>
	</div>
	<ScrollArea v-else>
		<section v-for="p in pages" :key="p.route" class="flex flex-col gap-0.5 pb-3" :aria-label="p.name">
			<TruncText :text="p.name" side="right" class="px-2 pb-1 pt-2 text-xs font-medium text-ink-gray-5" />
			<div v-for="t in p.items" :key="t.id" class="group relative rounded-[8px] hover:bg-surface-gray-2 focus-within:bg-surface-gray-2">
				<button type="button" class="block w-full rounded-[8px] px-2 py-1.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3" @click="$emit('choose', t.id)">
					<span class="flex items-center gap-2 pr-6">
						<span class="min-w-0 truncate text-p-sm font-medium text-ink-gray-8">{{ t.title }}</span>
						<Badge v-if="t.badge" class="shrink-0" theme="gray" variant="subtle" size="sm" :label="t.badge" />
					</span>
					<TweakChanges :changes="t.changes" />
				</button>
				<Tooltip text="Revert">
					<Button variant="ghost" size="xs" icon="lucide-x" aria-label="Revert tweak" class="absolute right-1 top-1.5 opacity-0 focus-visible:opacity-100 group-hover:opacity-100" @click="removeTweak(t.id)" />
				</Tooltip>
			</div>
		</section>
	</ScrollArea>
</template>
