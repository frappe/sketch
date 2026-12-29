<script setup lang="ts">
// A page led by a picture: a map, a plan or a drawing runs to the edges, full height, and the work stands in a column
// beside it. `split="half"` gives the two the same room (a form beside a picture). On a phone the picture is on top.
import { computed, inject, onMounted, provide, ref, type Ref } from 'vue'
import { Breadcrumbs, PageHeader } from 'frappe-ui'
import { UNFRAMED, tellLead } from './surfaces'
const props = withDefaults(defineProps<{
  title: string; back?: { label: string; to: string }; heading?: string; sub?: string
  /** `rail`: a list or one record beside a map. `half`: a form, or something to read. */
  split?: 'rail' | 'half'
  /** Where the work stands. */
  side?: 'start' | 'end'
}>(), { split: 'rail', side: 'start' })
defineSlots<{ picture(): any; default(): any; actions(): any }>()
// The column is one surface with one edge: a panel in it has no frame, and a Lead no box.
provide(UNFRAMED, computed(() => true))
tellLead(() => 'gray')
const top = inject<Ref<boolean> | null>('sketch-ui-top', null)
const bar = computed(() => !top?.value)
const shell = inject<{ set: (width: string) => void } | null>('sketch-ui-top-width', null)
onMounted(() => shell?.set('max-w-none !px-0'))
const lead = computed(() => props.heading ?? (bar.value ? undefined : props.title))
</script>

<template>
  <PageHeader v-if="bar">
    <RouterLink v-if="back" :to="back.to" :aria-label="`Back to ${back.label}`" class="-ms-1 me-1 grid size-8 shrink-0 place-items-center text-ink-gray-7 md:hidden"><span class="lucide-chevron-left size-5" aria-hidden="true" /></RouterLink>
    <Breadcrumbs :items="[...(back ? [{ label: back.label, route: back.to }] : []), { label: title }]" class="-ms-0.5 min-w-0" :class="back && 'max-md:hidden'" />
    <span v-if="back" class="min-w-0 truncate text-lg-medium text-ink-gray-9 md:hidden">{{ title }}</span>
    <div class="ms-auto flex shrink-0 items-center gap-2"><slot name="actions" /></div>
  </PageHeader>
  <div data-scene class="flex min-h-0 flex-1 flex-col max-lg:overflow-y-auto" :class="side === 'start' ? 'lg:flex-row-reverse' : 'lg:flex-row'">
    <div class="relative h-64 shrink-0 overflow-hidden bg-surface-gray-1 lg:h-auto lg:min-w-0 lg:flex-1 [&>svg]:size-full"><slot name="picture" /></div>
    <div class="shrink-0 border-outline-gray-1 lg:overflow-y-auto" :class="[split === 'half' ? 'lg:w-1/2' : 'lg:w-96', side === 'start' ? 'lg:border-e' : 'lg:border-s']">
      <div class="mx-auto w-full px-4 pt-5 pb-10" :class="split === 'half' ? 'max-w-lg sm:pt-10' : 'max-lg:max-w-2xl'" data-page data-short>
        <RouterLink v-if="!bar && back" :to="back.to" class="mb-4 inline-flex items-center gap-1 text-base text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-chevron-left size-4" aria-hidden="true" />{{ back.label }}</RouterLink>
        <div v-if="lead" class="mb-6 flex items-start gap-3">
          <div class="min-w-0 flex-1">
            <h1 class="text-2xl-semibold text-ink-gray-9">{{ lead }}</h1>
            <p v-if="sub" class="mt-2 text-p-base text-ink-gray-6">{{ sub }}</p>
          </div>
          <div v-if="!bar && $slots.actions" class="flex shrink-0 items-center gap-2"><slot name="actions" /></div>
        </div>
        <slot />
      </div>
    </div>
  </div>
</template>
