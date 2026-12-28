<script setup lang="ts">
// Where a focus page's one thing (a timer, a goal) stands: a large plain fill, so it has weight with nothing added.
import { computed } from 'vue'
import { tellGround } from './surfaces'
tellGround(computed(() => 'gray'))
</script>

<template>
  <section data-ground="gray" class="min-w-0 rounded-7 bg-surface-gray-1"><div class="mx-auto flex lg:min-h-[min(38rem,calc(100dvh-11rem))] w-full max-w-[30rem] flex-col items-center justify-center px-5 py-10 text-center [&_:has(>label)]:text-start [&_[data-rows]]:w-full [&_[data-rows]]:text-start [&_:has([data-rows])]:w-full" data-page><slot /></div></section>
</template>
