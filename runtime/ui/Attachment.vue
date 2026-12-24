<script setup lang="ts">
// A file beside a message, on one line: a small picture or the icon of its kind, then name and size. `removable` adds the cross.
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import { SOFT, type Tone } from './tones'
const props = defineProps<{ name: string; size?: string; /** A picture's address. */ url?: string; removable?: boolean }>()
defineEmits<{ remove: [] }>()
const KINDS: [RegExp, string, Tone][] = [
  [/^pdf$/, 'lucide-file-text', 'red'], [/^(xlsx?|csv|numbers|ods)$/, 'lucide-file-spreadsheet', 'green'], [/^(docx?|pages|odt|rtf)$/, 'lucide-file-text', 'blue'],
  [/^(pptx?|key|odp)$/, 'lucide-presentation', 'orange'], [/^(png|jpe?g|gif|webp|svg|heic)$/, 'lucide-image', 'violet'], [/^(mp3|wav|m4a)$/, 'lucide-audio-lines', 'pink'], [/^(mp4|mov|webm)$/, 'lucide-film', 'pink'], [/^(zip|rar|gz)$/, 'lucide-file-archive', 'amber'],
]
const ending = computed(() => /\.(\w{1,5})$/.exec(props.name)?.[1].toLowerCase() ?? '')
const kind = computed(() => KINDS.find(([is]) => is.test(ending.value)))
// The icon stands on the chip's own gray, so it takes the ink of its colour and not the square.
const ink = computed(() => SOFT[kind.value?.[2] ?? 'gray'].split(' ')[1])
</script>

<template>
  <span class="flex h-7 max-w-60 shrink-0 items-center gap-1.5 rounded-4 bg-surface-gray-2 text-sm" :class="[url ? 'ps-1' : 'ps-2', removable ? 'pe-0.5' : 'pe-2']" :title="name">
    <img v-if="url" :src="url" alt="" class="size-5 shrink-0 rounded-1 object-cover" />
    <span v-else :class="[kind?.[1] ?? 'lucide-file', ink]" class="size-4 shrink-0" aria-hidden="true" />
    <span class="min-w-0 truncate text-ink-gray-8">{{ name }}</span>
    <span v-if="size" class="shrink-0 text-ink-gray-5">{{ size }}</span>
    <Button v-if="removable" variant="ghost" size="xs" icon="lucide-x" :label="`Remove ${name}`" class="!text-ink-gray-5" @click="$emit('remove')" />
  </span>
</template>
