<script setup lang="ts">
// A file beside a message, on one line: a small picture or the icon of its kind, then name and size. `removable` adds the cross.
import { computed } from 'vue'
import { Badge, Button } from 'frappe-ui'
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
  <Badge size="lg" class="max-w-60 shrink-0" :title="name">
    <template #prefix>
      <img v-if="url" :src="url" alt="" class="size-4 max-w-none rounded-1 object-cover" />
      <span v-else :class="[kind?.[1] ?? 'lucide-file', ink]" class="size-3.5 shrink-0" aria-hidden="true" />
    </template>
    <span class="min-w-0 truncate">{{ name }}<span v-if="size" class="ms-1.5 text-ink-gray-5">{{ size }}</span></span>
    <template v-if="removable" #suffix><Button variant="ghost" size="xs" icon="lucide-x" :label="`Remove ${name}`" @click="$emit('remove')" /></template>
  </Badge>
</template>
