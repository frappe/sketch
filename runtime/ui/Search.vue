<script setup lang="ts">
// The palette behind AppShell's Search: the app's pages, and the records it was given. Loaded on first use.
import { CommandPalette, CommandPaletteEmpty, CommandPaletteGroup, CommandPaletteInput, CommandPaletteItem, CommandPaletteList } from 'frappe-ui/experimental'
import { useRouter } from 'vue-router'
import Mark from './Mark.vue'
type Item = { label: string; to: string; icon?: string; company?: string; person?: string }
defineProps<{ groups: { label: string; items: Item[] }[] }>()
const open = defineModel<boolean>('open')
const router = useRouter()
</script>

<template>
  <CommandPalette v-model:open="open" @select="(item: Item) => router.push(item.to)">
    <CommandPaletteInput placeholder="Search" />
    <CommandPaletteList>
      <CommandPaletteGroup v-for="g in groups" :key="g.label" :label="g.label">
        <CommandPaletteItem v-for="n in g.items" :key="n.label" :value="n">
          <span class="flex items-center gap-2.5"><Mark v-if="n.company || n.person" :company="n.company" :person="n.person" size="sm" /><span v-else :class="n.icon ?? 'lucide-arrow-right'" class="size-4 text-ink-gray-6" aria-hidden="true" />{{ n.label }}</span>
        </CommandPaletteItem>
      </CommandPaletteGroup>
    </CommandPaletteList>
    <CommandPaletteEmpty>No matches</CommandPaletteEmpty>
  </CommandPalette>
</template>
