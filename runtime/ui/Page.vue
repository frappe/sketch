<script setup lang="ts">
// A page inside AppShell: the top bar, the gutters and the width. `fill` gives a board or split view the full height;
// #panel adds a full-height side column (a record's fields). `cards="gray"` draws every card on the page gray.
import { computed, inject, type Ref } from 'vue'
import { Breadcrumbs, PageHeader } from 'frappe-ui'
import { tellCards, type Surface } from './surfaces'
const props = withDefaults(defineProps<{
  title: string; back?: { label: string; to: string }
  width?: 'narrow' | 'default' | 'wide' | 'full'; fill?: boolean; heading?: string; sub?: string; cards?: Surface
}>(), { width: 'full' })
tellCards(() => props.cards)
const W = { narrow: 'max-w-[45rem]', default: 'max-w-[60rem]', wide: 'max-w-[76rem]', full: '' }
// Under a top nav the page has no bar of its own: its title and actions sit in the content.
const top = inject<Ref<boolean> | null>('sketch-ui-top', null)
const bar = computed(() => !top?.value)
// Every page then shares the nav's width, so the left edge stays put from one page to the next. A form stays narrow.
const widest = computed(() => (bar.value || props.width === 'narrow' ? W[props.width] : 'max-w-[72rem]'))
const title1 = computed(() => props.heading ?? (bar.value ? undefined : props.title))
const crumbs = computed(() => [...(props.back ? [{ label: props.back.label, route: props.back.to }] : []), { label: props.title }])
</script>

<template>
  <PageHeader v-if="bar">
    <RouterLink v-if="back" :to="back.to" :aria-label="`Back to ${back.label}`" class="-ms-1 me-1 grid size-8 shrink-0 place-items-center text-ink-gray-7 md:hidden"><span class="lucide-chevron-left size-5" aria-hidden="true" /></RouterLink>
    <Breadcrumbs :items="crumbs" class="-ms-0.5 min-w-0" :class="back && 'max-md:hidden'" />
    <span v-if="back" class="min-w-0 truncate text-lg-medium text-ink-gray-9 md:hidden">{{ title }}</span>
    <div class="ms-auto flex shrink-0 items-center gap-2"><slot name="actions" /></div>
  </PageHeader>
  <div v-if="$slots.panel" class="flex min-h-0 flex-1 max-lg:flex-col max-lg:overflow-y-auto">
    <div class="min-w-0 flex-1 px-3 pt-6 pb-10 sm:px-6 lg:overflow-y-auto"><div class="mx-auto w-full" :class="widest" data-page><slot /></div></div>
    <aside class="w-full shrink-0 border-outline-gray-1 px-3 py-5 max-lg:border-t sm:px-5 lg:w-[21rem] lg:overflow-y-auto lg:border-s"><slot name="panel" /></aside>
  </div>
  <div v-else-if="fill" class="flex min-h-0 flex-1 flex-col px-3 pt-4 sm:px-5"><slot /></div>
  <div v-else class="min-h-0 flex-1 overflow-y-auto" :class="!bar && 'sm:px-5'">
    <div class="mx-auto w-full px-3 pt-5 pb-12" data-page :data-short="width === 'narrow' || undefined" :class="[widest, bar && 'sm:px-5', title1 && 'sm:pt-8']">
      <RouterLink v-if="!bar && back" :to="back.to" class="mb-4 inline-flex items-center gap-1 text-base text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-chevron-left size-4" aria-hidden="true" />{{ back.label }}</RouterLink>
      <div v-if="title1" class="mb-6 flex flex-wrap items-start gap-4">
        <div class="min-w-0">
          <h1 class="text-4xl-semibold text-ink-gray-9">{{ title1 }}</h1>
          <p v-if="sub" class="mt-2 text-p-base text-ink-gray-6">{{ sub }}</p>
        </div>
        <div v-if="$slots.lead || (!bar && $slots.actions)" class="ms-auto flex h-8 items-center gap-2"><slot name="lead" /><slot v-if="!bar" name="actions" /></div>
      </div>
      <slot />
    </div>
  </div>
</template>
