<script setup lang="ts">
import { ref } from 'vue'
import Contents from './Contents.vue'
import { useLanding } from './landing'

// The frame of every reading page: a 740px column in the middle, the contents list to its right.
// Leave `sections` out on a short page. `wide` is for pages of screenshots: up to 1280px, and no contents list.
defineProps<{ sections?: { id: string; label: string }[]; wide?: boolean }>()
const page = ref<HTMLElement>()
const { target, pick, follow } = useLanding(page)
</script>

<template>
  <div
    ref="page"
    data-reading
    class="mx-auto px-5 pb-24 pt-10 text-ink-gray-9 break-words lg:pt-16"
    :class="wide ? 'max-w-[1320px]' : 'max-w-[780px] min-[1160px]:grid min-[1160px]:max-w-none min-[1160px]:grid-cols-[minmax(0,1fr)_740px_minmax(0,1fr)]'"
    @click="follow"
  >
    <header class="min-[1160px]:col-start-2" :class="[sections?.length && !wide && 'max-[1159px]:mb-8', wide && 'max-w-[740px]']"><slot name="header" /></header>
    <Contents
      v-if="sections?.length && !wide"
      :sections="sections"
      :target="target"
      class="min-[1160px]:col-start-3 min-[1160px]:row-span-2 min-[1160px]:row-start-1 min-[1160px]:ml-[clamp(32px,10vw-64px,96px)]"
      @pick="pick"
    />
    <!-- The margin keeps a section a link opens clear of the row of links a phone holds at the top. -->
    <main class="space-y-16 pt-10 min-[1160px]:col-start-2 [&>section]:scroll-mt-16"><slot /></main>
  </div>
</template>
