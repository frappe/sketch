<script setup lang="ts">
// The bar over a Page or a Scene, under a sidebar. On a phone the title of a page of the nav opens every other page, and
// Search stands beside the actions.
import { computed, inject } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { Breadcrumbs, Button, PageHeader } from 'frappe-ui'
import Account from './Account.vue'
import { PHONE } from './surfaces'
const props = defineProps<{ title: string; back?: { label: string; to: RouteLocationRaw } }>()
const phone = inject(PHONE, null)
// A page with a way back is not a page of the nav.
const openMenu = computed(() => (props.back ? undefined : phone?.openMenu.value))
const openSearch = computed(() => (props.back ? undefined : phone?.openSearch.value))
const crumbs = computed(() => [...(props.back ? [{ label: props.back.label, route: props.back.to }] : []), { label: props.title }])
</script>

<template>
  <PageHeader>
    <RouterLink v-if="back" :to="back.to" :aria-label="`Back to ${back.label}`" class="-ms-1 me-1 grid size-8 shrink-0 place-items-center text-ink-gray-7 md:hidden"><span class="lucide-chevron-left size-5" aria-hidden="true" /></RouterLink>
    <button v-if="openMenu" type="button" :aria-label="`${title}, all pages`" aria-haspopup="dialog" class="-ms-0.5 flex h-8 min-w-0 items-center gap-1 rounded-4 px-0.5 text-lg-medium text-ink-gray-9" @click="openMenu">
      <span class="truncate">{{ title }}</span><span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
    </button>
    <Breadcrumbs v-else :items="crumbs" class="-ms-0.5 min-w-0" :class="back && 'max-md:hidden'" />
    <span v-if="back" class="min-w-0 truncate text-lg-medium text-ink-gray-9 md:hidden">{{ title }}</span>
    <div class="ms-auto flex shrink-0 items-center gap-2"><Button v-if="openSearch" variant="ghost" icon="lucide-search" label="Search" @click="openSearch" /><slot name="actions" /><Account v-if="phone?.account.value" :name="phone.account.value" /></div>
  </PageHeader>
</template>
