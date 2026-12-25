<script setup lang="ts">
// A page inside AppShell: the top bar, the gutters and the width. `fill` gives a board or split view the full height;
// #panel adds a full-height side column (a record's fields). `cards="gray"` draws every card on the page gray.
import { computed, inject, watchEffect, type Ref } from 'vue'
import { Breadcrumbs, PageHeader } from 'frappe-ui'
import SideColumn from './SideColumn.vue'
import { tellCards, type Surface } from './surfaces'
const props = withDefaults(defineProps<{
  title: string; back?: { label: string; to: string }
  width?: 'focus' | 'narrow' | 'default' | 'wide' | 'full'; fill?: boolean; heading?: string; sub?: string; cards?: Surface
}>(), { width: 'full' })
tellCards(() => props.cards)
// `focus` holds one thing (a timer, a check-in) in the middle of the screen, and its controls keep to its width.
const W = { focus: 'max-w-[26rem]', narrow: 'max-w-[45rem]', default: 'max-w-[60rem]', wide: 'max-w-[76rem]', full: '' }
// Under a top nav the page has no bar of its own: its title and actions sit in the content.
const top = inject<Ref<boolean> | null>('sketch-ui-top', null)
const bar = computed(() => !top?.value)
// Every page then shares the nav's width, so the left edge stays put from one page to the next. A form stays narrow.
const shell = inject<{ alone: () => boolean; set: (width: string) => void } | null>('sketch-ui-top-width', null)
const own = () => props.width === 'narrow' || props.width === 'focus' || (props.width === 'default' && shell?.alone())
const widest = computed(() => (bar.value || own() ? W[props.width] : 'max-w-[72rem]'))
// The top bar lines up with what is under it: a board fills the screen, and so does a one-page app with a side column.
const slots = defineSlots<any>()
const beside = computed(() => !!slots.panel && !shell?.alone())
watchEffect(() => shell?.set(props.fill ? 'max-w-none !px-0' : slots.panel ? (shell.alone() ? 'max-w-none !px-1' : '') : shell.alone() && props.width !== 'focus' && own() ? W[props.width] : ''))
const title1 = computed(() => props.heading ?? (bar.value || props.width === 'focus' ? undefined : props.title))
const crumbs = computed(() => [...(props.back ? [{ label: props.back.label, route: props.back.to }] : []), { label: props.title }])
</script>

<template>
  <PageHeader v-if="bar">
    <RouterLink v-if="back" :to="back.to" :aria-label="`Back to ${back.label}`" class="-ms-1 me-1 grid size-8 shrink-0 place-items-center text-ink-gray-7 md:hidden"><span class="lucide-chevron-left size-5" aria-hidden="true" /></RouterLink>
    <Breadcrumbs :items="crumbs" class="-ms-0.5 min-w-0" :class="back && 'max-md:hidden'" />
    <span v-if="back" class="min-w-0 truncate text-lg-medium text-ink-gray-9 md:hidden">{{ title }}</span>
    <div class="ms-auto flex shrink-0 items-center gap-2"><slot name="actions" /></div>
  </PageHeader>
  <div v-if="$slots.panel" class="flex min-h-0 flex-1 max-lg:flex-col max-lg:overflow-y-auto" :class="!bar && beside && 'mx-auto w-full max-w-[72rem]'">
    <div class="min-w-0 flex-1 px-3 pt-6 pb-10 lg:overflow-y-auto" :class="!bar && beside ? 'sm:pe-6' : 'sm:px-6'"><div class="mx-auto w-full" :class="widest" data-page><slot /></div></div>
    <SideColumn><slot name="panel" /></SideColumn>
  </div>
  <div v-else-if="fill" class="flex min-h-0 flex-1 flex-col px-3 pt-4 sm:px-5"><slot /></div>
  <div v-else class="min-h-0 flex-1 overflow-y-auto" :class="!bar && 'sm:px-5'">
    <div class="mx-auto w-full px-3 pt-5 pb-12" data-page :data-short="width === 'narrow' || width === 'focus' || undefined" :class="[widest, bar && 'sm:px-5', title1 && 'sm:pt-8', width === 'focus' && 'flex min-h-full flex-col items-center justify-center text-center [&_:has(>label)]:text-start']">
      <RouterLink v-if="!bar && back" :to="back.to" class="mb-4 inline-flex items-center gap-1 text-base text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-chevron-left size-4" aria-hidden="true" />{{ back.label }}</RouterLink>
      <!-- A focus page's heading spans its content: in the middle, or at the start when something sits beside it. -->
      <div v-if="title1" class="mb-6 flex flex-wrap items-start gap-4" :class="width === 'focus' && 'w-full !flex-nowrap text-start'">
        <div class="min-w-0" :class="width === 'focus' && !$slots.lead && (bar || !$slots.actions) && 'mx-auto text-center'">
          <h1 class="text-ink-gray-9" :class="width === 'focus' ? 'text-2xl-semibold' : 'text-4xl-semibold'">{{ title1 }}</h1>
          <p v-if="sub" class="mt-2 text-p-base text-ink-gray-6">{{ sub }}</p>
        </div>
        <div v-if="$slots.lead || (!bar && $slots.actions)" class="ms-auto flex h-8 shrink-0 items-center gap-2"><slot name="lead" /><slot v-if="!bar" name="actions" /></div>
      </div>
      <slot />
    </div>
  </div>
</template>
