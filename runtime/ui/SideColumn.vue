<script setup lang="ts">
// The side column of a Page. Its edge is the one line it needs, so a Panel in it draws no frame and a card in it is gray.
import { computed, provide } from 'vue'
import { IN_COLUMN, tellGround } from './surfaces'
tellGround(computed(() => 'outline'))
provide(IN_COLUMN, true)
</script>

<template>
  <aside data-side class="w-full shrink-0 border-outline-gray-1 px-3 py-5 max-lg:border-t sm:px-5 lg:w-[21rem] lg:overflow-y-auto lg:border-s"><slot /></aside>
</template>
