<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { Button } from 'frappe-ui'

// A screenshot, or the `crop` of it. A click opens the whole of it large. For `Screen` and `Fix`.
// `actual` keeps it at the size it had on its own screen, beside something drawn at that size. `screen` is how many px wide
// that screen was, for when the picture does not tell.
export type Part = { x: number; y: number; width: number; height: number }
const props = defineProps<{ src: string; alt: string; crop?: Part; actual?: boolean; screen?: number }>()
const emit = defineEmits<{ sized: [ratio: number] }>()
const size = ref<[number, number]>()
const dialog = ref<HTMLDialogElement>()
const large = ref(false)

const frame = computed(() => props.crop && { aspectRatio: size.value ? (size.value[0] * props.crop.width) / (size.value[1] * props.crop.height) : 2 })
// A screenshot of a sharp screen has two or three dots for each px. Its width tells: twice or three times a phone's, or a
// laptop's from 1800. A tall one of 1280 is a whole page of a laptop, not a phone.
const phone = (width: number) => (width >= 720 && width <= 880) || (width >= 1080 && width <= 1320 && width !== 1280)
const actualWidth = computed(() => {
  if (!props.actual || !size.value) return
  const [width, height] = size.value
  const screen = props.screen ?? (height > width && phone(width) ? 390 : width >= 1800 ? 1280 : width)
  return `${Math.round((screen * (props.crop?.width ?? 100)) / 100)}px`
})
const picture = computed(() => {
  const { crop } = props
  if (!crop) return
  return { width: `${10000 / crop.width}%`, left: `${(-100 * crop.x) / crop.width}%`, top: `${(-100 * crop.y) / crop.height}%` }
})
function measure(event: Event) {
  const image = event.target as HTMLImageElement
  size.value = [image.naturalWidth || 1, image.naturalHeight || 1]
}
// The shape of what shows. The crop can change after the picture is there.
const ratio = computed(() => size.value && (size.value[0] * (props.crop?.width ?? 100)) / (size.value[1] * (props.crop?.height ?? 100)))
watch(ratio, (now) => now && emit('sized', now))
async function open() {
  large.value = true
  await nextTick()
  dialog.value!.showModal()
}

// `check` reports this line, so the agent learns why there is no picture.
if (!props.src) console.error('A screenshot has no `src`: import it from ../assets/<name>.js')
</script>

<template>
  <button
    type="button"
    class="relative block w-full cursor-zoom-in overflow-hidden rounded-5 border border-outline-gray-2 outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4"
    :style="[frame, actualWidth && { width: actualWidth, maxWidth: '100%' }]"
    :aria-label="`Open large: ${alt}`"
    @click="open"
  >
    <img :src="src" :alt="alt" class="block w-full max-w-none" :class="crop && 'absolute'" :style="picture" @load="measure" />
  </button>
  <!-- A phone shows it wider than itself, to be moved about: its own width would be no larger. -->
  <dialog
    ref="dialog"
    class="m-auto max-h-[94dvh] max-w-[96vw] overflow-auto rounded-5 bg-surface-base p-0 backdrop:bg-black/60"
    :aria-label="alt"
    @click="dialog!.close()"
    @close="large = false"
  >
    <template v-if="large">
      <div class="sticky left-0 top-0 z-10 h-0 w-full"><Button class="absolute right-2 top-2" icon="lucide-x" label="Close" variant="outline" /></div>
      <img :src="src" :alt="alt" class="block max-sm:w-[220vw] max-sm:max-w-none" />
    </template>
  </dialog>
</template>
