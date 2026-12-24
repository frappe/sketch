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
  <Badge size="lg" :label="name" class="max-w-60 shrink-0 !h-7 !gap-1.5 !rounded-4 !text-sm !tracking-normal !text-ink-gray-8 [&>*:not(:nth-child(2))]:!size-auto" :class="[url ? '!ps-1' : '!ps-2', removable ? '!pe-0.5' : '!pe-2']" :title="name">
    <template #prefix>
      <img v-if="url" :src="url" alt="" class="size-5 rounded-1 object-cover" />
      <span v-else :class="[kind?.[1] ?? 'lucide-file', ink]" class="size-4" aria-hidden="true" />
    </template>
    <template v-if="size || removable" #suffix>
      <span v-if="size" class="text-ink-gray-5" :class="removable && 'me-1.5'">{{ size }}</span>
      <Button v-if="removable" variant="ghost" size="xs" icon="lucide-x" :label="`Remove ${name}`" class="!text-ink-gray-5" @click="$emit('remove')" />
    </template>
  </Badge>
</template>
