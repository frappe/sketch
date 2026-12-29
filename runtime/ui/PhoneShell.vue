<script setup lang="ts">
// AppShell on a phone: a tab bar with a Profile tab, and sheets for the menu and for Search.
import { computed, provide, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { Button, MobileNav, MobileNavItem, MobileShell } from 'frappe-ui'
import Account from './Account.vue'
import { holdCurrentTab } from './hold'
import Mark from './Mark.vue'
import MenuSheet from './MenuSheet.vue'
import type { NavGroup, NavItem } from './nav'
import Profile from './Profile.vue'
import SearchSheet from './SearchSheet.vue'
import { PHONE } from './surfaces'

const props = defineProps<{
  name: string; logo?: string; user?: { name: string; sub?: string }; top: boolean
  /** The nav, its plain pages first, and what stands at the foot of the sidebar. */
  groups: NavGroup[]; bottom: NavItem[]; isActive: (item: NavItem) => boolean
  /** What Search finds, in an app that has it. */
  found?: NavGroup[]
}>()
const searching = defineModel<boolean>('searching')
const menu = ref(false)
const openMenu = () => { menu.value = true }
const openSearch = () => { searching.value = true }

const route = useRoute()
const router = useRouter()
// Back changes the page: a sheet does not stay open over another one.
watch(() => route.fullPath, () => { menu.value = searching.value = false })

const pages = computed(() => props.groups[0].items)
const named = computed(() => props.groups.slice(1))
const all = computed(() => [...props.groups.flatMap((g) => g.items), ...props.bottom])
// The tab bar holds pages. The named groups (pinned records, saved views) stay in the menu.
const tabs = computed(() => (pages.value.length ? pages.value : all.value).slice(0, 4))
// One page has no other to go to.
const tabbed = computed(() => all.value.length > 1)
// What stands at the foot of the sidebar is on Profile. With nobody signed in there is no Profile, so the menu has it.
const menuPages = computed(() => (props.user ? pages.value : [...pages.value, ...props.bottom]))
const hidden = computed(() => menuPages.value.length > tabs.value.length || named.value.length > 0)

// Profile is no page of the app, so it is a query on the page it was opened from: Back closes it, and a reload keeps it.
const PROFILE = 'sketch-profile'
const onProfile = computed(() => !!props.user && route.query[PROFILE] !== undefined)
const profile = computed(() => ({ query: { ...route.query, [PROFILE]: '' } }))
const isFoot = computed(() => props.bottom.some(props.isActive))
const hold = holdCurrentTab(openMenu)

provide(PHONE, {
  openMenu: computed(() => (tabbed.value ? openMenu : undefined)),
  openSearch: computed(() => (props.found ? openSearch : undefined)),
  back: computed(() => (props.user && isFoot.value ? { label: 'Profile', to: profile.value } : undefined)),
  account: computed(() => (tabbed.value ? undefined : props.user?.name)),
})
</script>

<template>
  <MobileShell>
    <div class="flex h-full flex-col">
      <!-- Under a top nav a page has no bar of its own, so the brand stands here. With more pages than tabs it opens them all. -->
      <header v-if="top && !onProfile" class="flex h-12 shrink-0 items-center gap-2 border-b border-outline-gray-1 px-3">
        <component :is="hidden ? 'button' : RouterLink" v-bind="hidden ? { type: 'button', 'aria-haspopup': 'dialog', 'aria-expanded': menu, onClick: openMenu } : { to: '/' }" class="flex min-w-0 items-center gap-2">
          <Mark :company="logo ? undefined : name" :image="logo" size="md" /><span class="truncate text-lg-semibold text-ink-gray-9">{{ name }}</span><span v-if="hidden" class="lucide-chevron-down size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
        </component>
        <div class="ms-auto flex shrink-0 items-center gap-2">
          <Button v-if="found" variant="ghost" icon="lucide-search" label="Search" @click="openSearch" />
          <slot name="actions" />
          <Account v-if="user && !tabbed" :name="user.name" />
        </div>
      </header>
      <Profile v-if="user && onProfile" :user="user" :items="bottom" />
      <RouterView v-else />
    </div>
    <template v-if="tabbed" #nav>
      <MobileNav class="select-none [&_a]:[-webkit-touch-callout:none]" v-on="hold.press" @click.capture="hold.click">
        <MobileNavItem v-for="n in tabs" :key="n.to" :label="n.label" :icon="n.icon ?? 'lucide-circle'" :route="n.to" :active="!onProfile && isActive(n)" @click="onProfile && router.push(n.to)" />
        <MobileNavItem v-if="user" label="Profile" :active="onProfile || isFoot" @click="onProfile || router.push(profile)">
          <template #default="{ active }"><span class="grid size-6 place-items-center rounded-full" :class="active && 'ring-2 ring-outline-gray-5'"><Mark :person="user.name" size="md" /></span></template>
        </MobileNavItem>
      </MobileNav>
      <MenuSheet v-model:open="menu" :pages="menuPages" :groups="named" :is-active="(n) => !onProfile && isActive(n)" />
    </template>
  </MobileShell>
  <SearchSheet v-if="found" v-model:open="searching" :groups="found" />
</template>
