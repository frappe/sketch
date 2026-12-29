<script setup lang="ts">
// A page inside AppShell: the top bar, the gutters and the width. `fill` gives a board or split view the full height;
// #panel adds a full-height side column (a record's fields); #beside puts one quiet card next to a list or a timer. `cards="gray"` draws every card on the page gray.
import { computed, inject, provide, ref, watch } from 'vue'
import { createReusableTemplate } from '@vueuse/core'
import { Breadcrumbs, Button, PageHeader } from 'frappe-ui'
import SideColumn from './SideColumn.vue'
import Stage from './Stage.vue'
import { RECORD, SHELL, UNFRAMED, tellCards, tellLead, type NavWidth, type Surface } from './surfaces'
const props = withDefaults(defineProps<{
  title: string; back?: { label: string; to: string }
  width?: 'focus' | 'narrow' | 'default' | 'wide' | 'full'; fill?: boolean; heading?: string; sub?: string; cards?: Surface
}>(), { width: 'full' })
const slots = defineSlots<any>()
// Next to a plain list a card is gray too, so no frame stands on the page.
tellCards(() => props.cards ?? (slots.beside ? 'gray' : undefined))
tellLead(() => props.cards ?? (props.width === 'wide' && !slots.beside ? 'outline' : 'gray'))
// `focus` holds one thing (a timer, a check-in) on a gray stage in the middle of the screen.
const W = { focus: 'max-w-3xl', narrow: 'max-w-2xl', default: 'max-w-5xl', wide: 'max-w-7xl', full: '' }
// A record is read down one column, and a form too: their panels stand on the page with no frame around them.
const record = ref(false)
provide(RECORD, () => (record.value = true))
provide(UNFRAMED, computed(() => !slots.beside && (record.value || props.width === 'narrow')))
// Under a top nav the page has no bar of its own: its title and actions sit in the content.
const shell = inject(SHELL, null)
const bar = computed(() => !shell?.top.value)
// How wide the content is, and the top nav with it. Under a nav every page shares one width, so the left edge stays put
// from one page to the next: only a form, a focus page and an app's one page have their own (`own`).
const layout = computed<{ content: string; nav: NavWidth }>(() => {
  const { width, fill } = props, alone = !!shell?.alone.value
  const own = width === 'narrow' || width === 'focus' || (width === 'default' && alone)
  const content = bar.value || own ? W[width] : 'max-w-6xl'
  const reads = record.value && width !== 'wide'
  if (slots.panel) return { content: slots.beside ? W.default : reads ? W.narrow : content, nav: fill ? 'fill' : alone ? 'edge' : 'shared' }
  if (fill) return { content: '', nav: 'fill' }
  if (slots.beside) return { content: W.default, nav: 'default' }
  if (reads && bar.value) return { content: 'max-w-3xl', nav: 'shared' }
  return { content, nav: alone && (width === 'narrow' || width === 'default') ? width : 'shared' }
})
watch(() => layout.value.nav, (nav) => shell?.fit(nav), { immediate: true })
// With several pages, a page and its side column stand under the nav's width together.
const centred = computed(() => !!shell?.top.value && !shell.alone.value)
// The back link, the title and the actions, at the top of the content. Beside a side column a RecordHeader already has the name.
const [HeadTemplate, Head] = createReusableTemplate()
const title1 = computed(() => (slots.panel && record.value ? undefined : props.heading ?? (bar.value || props.width === 'focus' ? undefined : props.title)))
// On a phone a page of the nav has its title as the way to every other page, and one opened from Profile goes back there.
const back = computed(() => props.back ?? shell?.back.value)
const openMenu = computed(() => (back.value ? undefined : shell?.openMenu.value))
const openSearch = computed(() => (back.value ? undefined : shell?.openSearch.value))
const crumbs = computed(() => [...(props.back ? [{ label: props.back.label, route: props.back.to }] : []), { label: props.title }])
</script>

<template>
  <HeadTemplate>
    <!-- With no title under it, the back link shares the line of the actions. -->
    <RouterLink v-if="!bar && back" :to="back.to" class="inline-flex items-center gap-1 text-base text-ink-gray-6 hover:text-ink-gray-9" :class="title1 || !$slots.actions ? 'mb-4' : 'float-start h-8'"><span class="lucide-chevron-left size-4" aria-hidden="true" />{{ back.label }}</RouterLink>
    <!-- A focus page's heading spans its content: in the middle, or at the start when something sits beside it. -->
    <div v-if="title1 || (!bar && $slots.actions)" class="mb-6 flex flex-wrap items-start gap-4" :class="[!title1 && 'mt-0', width === 'focus' && 'w-full !flex-nowrap text-start']">
      <div v-if="title1" class="min-w-0 flex-1 basis-56 max-sm:basis-40" :class="width === 'focus' && !$slots.lead && (bar || !$slots.actions) && 'mx-auto text-center'">
        <h1 class="text-2xl-semibold text-ink-gray-9">{{ title1 }}</h1>
        <p v-if="sub" class="mt-2 text-p-base text-ink-gray-6">{{ sub }}</p>
      </div>
      <div v-if="$slots.lead || (!bar && $slots.actions)" class="ms-auto flex h-8 shrink-0 items-center gap-2"><slot name="lead" /><slot v-if="!bar" name="actions" /></div>
    </div>
  </HeadTemplate>
  <PageHeader v-if="bar">
    <RouterLink v-if="back" :to="back.to" :aria-label="`Back to ${back.label}`" class="-ms-1 me-1 grid size-8 shrink-0 place-items-center text-ink-gray-7 md:hidden"><span class="lucide-chevron-left size-5" aria-hidden="true" /></RouterLink>
    <button v-if="openMenu" type="button" :aria-label="`${title}, all pages`" aria-haspopup="dialog" class="-ms-0.5 flex h-8 min-w-0 items-center gap-1 rounded-4 px-0.5 text-lg-medium text-ink-gray-9" @click="openMenu">
      <span class="truncate">{{ title }}</span><span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
    </button>
    <Breadcrumbs v-else :items="crumbs" class="-ms-0.5 min-w-0" :class="back && 'max-md:hidden'" />
    <span v-if="back" class="min-w-0 truncate text-lg-medium text-ink-gray-9 md:hidden">{{ title }}</span>
    <div class="ms-auto flex shrink-0 items-center gap-2"><Button v-if="openSearch" variant="ghost" icon="lucide-search" label="Search" @click="openSearch" /><slot name="actions" /></div>
  </PageHeader>
  <div v-if="$slots.panel" class="flex min-h-0 flex-1 max-lg:flex-col max-lg:overflow-y-auto" :class="centred && 'mx-auto w-full max-w-6xl'">
    <div class="min-w-0 flex-1 px-3 pt-6 pb-10 lg:overflow-y-auto" :class="centred ? 'sm:pe-6' : 'sm:px-6'"><div class="mx-auto w-full" :class="layout.content" data-page><Head v-if="!bar" /><slot /></div></div>
    <SideColumn><slot name="panel" /></SideColumn>
  </div>
  <template v-else-if="fill">
    <div v-if="!bar" class="-mb-4 shrink-0 px-3 pt-4 sm:px-5"><Head /></div>
    <div class="flex min-h-0 flex-1 flex-col px-3 pt-4 sm:px-5"><slot /></div>
  </template>
  <div v-else class="min-h-0 flex-1 overflow-y-auto" :class="!bar && 'sm:px-5'">
    <div class="mx-auto w-full px-3 pt-5 pb-12" data-page :data-short="width === 'narrow' || width === 'focus' || undefined" :class="[layout.content, bar && 'sm:px-5', title1 && 'sm:pt-8', width === 'focus' && !$slots.beside && 'flex min-h-full flex-col justify-center']">
      <Head />
      <div v-if="$slots.beside" class="grid items-start gap-x-10 gap-y-6 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <Stage v-if="width === 'focus'"><slot /></Stage>
        <div v-else class="min-w-0" data-page><slot /></div>
        <div class="flex min-w-0 flex-col gap-4" data-beside><slot name="beside" /></div>
      </div>
      <Stage v-else-if="width === 'focus'"><slot /></Stage>
      <slot v-else />
    </div>
  </div>
</template>
