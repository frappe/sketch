<script setup lang="ts">
/**
 * The page every sign-in screen shares: one white page, no card, the Sketch mark, a heading and a line under it, then
 * the content. `/login` (`sketch/www/login.html`) draws the same page with the same offsets, so the logo and heading
 * sit at the same spot on each screen. The column is centred; the logo, heading and fields share its left edge.
 * Both lines may name an organisation, which can be one long word, so they break anywhere.
 */
import SketchLogo from './SketchLogo.vue'

defineProps<{ title: string; subtitle: string }>()
</script>

<template>
  <div class="min-h-dvh bg-surface-base px-4 pb-10 pt-36 max-md:pt-16">
    <div class="mx-auto w-full max-w-[22rem]">
      <SketchLogo class="size-10" />
      <h1 class="mt-3 text-3xl font-semibold text-ink-gray-9 [overflow-wrap:anywhere]">{{ title }}</h1>
      <p class="mt-1.5 text-p-base text-ink-gray-6 [overflow-wrap:anywhere]">{{ subtitle }}</p>
      <div class="mt-6">
        <slot />
      </div>
    </div>
  </div>
</template>
