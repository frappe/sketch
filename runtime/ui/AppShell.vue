<script setup lang="ts">
// The whole frame: sidebar with logo, search, sections, counts and the account menu (theme included) on a desktop;
// a tab bar with a Profile tab, and sheets for the menu and Search, on a phone. App.vue is one <AppShell> with your nav. `layout="top"` puts the nav in a bar
// across the top, for a site customers use (booking, a shop, a portal) or an app of one or two pages.
import { computed, defineAsyncComponent, h, provide, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useMediaQuery } from '@vueuse/core'
import {
  Button, DesktopShell, Dropdown, MobileNav, MobileNavItem, MobileShell, Progress, ScrollArea, Sidebar, SidebarHeader, SidebarItem,
  useKeyboardShortcut,
} from 'frappe-ui'
import { logo } from 'sketch:people'
import { holdCurrentTab } from './hold'
import Mark from './Mark.vue'
import MenuSheet from './MenuSheet.vue'
import type { NavGroup, NavItem } from './nav'
import Profile from './Profile.vue'
import SearchSheet from './SearchSheet.vue'
import { SHELL, type NavWidth } from './surfaces'
import { useTheme } from './theme'
import type { Tone } from './tones'

const props = defineProps<{
  name: string; sub?: string; logo?: string
  /** Who is signed in. Left out on a page anyone opens (an invoice, a booking). */
  user?: { name: string; sub?: string }
  nav: (NavItem | NavGroup)[]; bottom?: NavItem[]
  /** A plan's limit, as a thin bar at the foot of the sidebar: { label: '48 of 100 seats', value: 48 }. */
  usage?: { label: string; value: number }
  /** Shows Search (⌘K). It finds the app's pages, and any groups of records passed here. */
  search?: boolean | NavGroup[]
  layout?: 'sidebar' | 'top'
  /** Recolours the charts, for a user who asked for a colour. Left out, they keep frappe-ui's own. */
  accent?: Tone
}>()
// One page needs no sidebar to reach it.
const top = computed(() => (props.layout ? props.layout === 'top' : props.nav.length < 2 && !props.bottom?.length))
// The bar shares the page's width when there is one page. With several it keeps one width, so the logo stays put.
const NAV: Record<NavWidth, string> = { shared: 'max-w-6xl', narrow: 'max-w-2xl', default: 'max-w-5xl', edge: 'max-w-none !px-1', fill: 'max-w-none !px-0' }
const navWidth = ref<NavWidth>('shared')
const Search = defineAsyncComponent(() => import('./Search.vue'))
const searching = ref(false)
// A record pinned in the nav is found once, with the other records.
const found = computed(() => {
  const records = Array.isArray(props.search) ? props.search : []
  const isRecord = (n: NavItem) => !!(n.company || n.person) || records.some((g) => g.items.some((item) => item.to === n.to))
  return [{ label: 'Pages', items: all.value.filter((n) => !isRecord(n)) }, ...records]
})
useKeyboardShortcut({ combo: 'Mod+K', allowInInput: true, handler: () => { if (props.search) searching.value = true } })

const desktop = useMediaQuery('(min-width: 768px)')
const route = useRoute()
const groups = computed<NavGroup[]>(() => {
  const plain = props.nav.filter((n): n is NavItem => 'to' in n)
  return [{ label: '', items: plain }, ...props.nav.filter((n): n is NavGroup => 'items' in n)]
})
const all = computed(() => [...groups.value.flatMap((g) => g.items), ...(props.bottom ?? [])])
// A phone's tab bar holds pages. The named groups (pinned records, saved views) stay in the menu.
const tabs = computed(() => (groups.value[0].items.length ? groups.value[0].items : all.value).slice(0, 4))
const isActive = (item: NavItem) => {
  const hit = (to: string) => route.path === to || (to !== '/' && route.path.startsWith(`${to}/`))
  // The longest match wins, so /jobs/12 lights Jobs and not Home.
  const best = all.value.filter((n) => hit(n.to)).sort((a, b) => b.to.length - a.to.length)[0]
  // Two items can share a page; only the first of them lights.
  return best === item
}
// ---- On a phone
const router = useRouter()
const menu = ref(false)
const openMenu = () => { menu.value = true }
const tabbed = computed(() => all.value.length > 1)
// What stands at the foot of the sidebar is on Profile. With nobody signed in there is no Profile, so the menu has it.
const menuPages = computed(() => (props.user ? groups.value[0].items : all.value.filter((n) => !groups.value.slice(1).some((g) => g.items.includes(n)))))
const hidden = computed(() => menuPages.value.length > tabs.value.length || groups.value.length > 1)
// Profile is no page of the app, so it is a query on the page it was opened from: Back closes it, and a reload keeps it.
const onProfile = computed(() => !desktop.value && !!props.user && route.query.profile !== undefined)
const profile = computed(() => ({ query: { ...route.query, profile: '' } }))
const isFoot = computed(() => !!props.bottom?.some(isActive))
const hold = holdCurrentTab(openMenu)
provide(SHELL, {
  top, alone: computed(() => groups.value[0].items.length < 2), fit: (width) => { navWidth.value = width },
  openMenu: computed(() => (!desktop.value && tabbed.value ? openMenu : undefined)),
  openSearch: computed(() => (!desktop.value && props.search ? () => { searching.value = true } : undefined)),
  back: computed(() => (!desktop.value && props.user && isFoot.value ? { label: 'Profile', to: profile.value } : undefined)),
})

const { themes } = useTheme()
const account = computed(() => [{
  label: 'Theme', icon: 'lucide-sun-moon',
  submenu: themes.value.map((t) => ({ ...t, slots: { suffix: ({ selected }: any) => (selected ? h('span', { class: 'lucide-check size-4 shrink-0 text-ink-gray-7' }) : null) } })),
}, { label: 'Log out', icon: 'lucide-log-out' }])
const brand = computed(() => props.logo ?? logo(props.name))
</script>

<template>
  <div :data-accent="accent" class="h-dvh w-full overflow-hidden bg-surface-base text-ink-gray-9">
    <div v-if="desktop && top" class="flex h-full flex-col">
      <header class="flex h-14 shrink-0 items-center border-b border-outline-gray-1 px-5">
        <div class="mx-auto flex w-full items-center gap-8 px-3" :class="NAV[navWidth]">
          <RouterLink to="/" class="flex items-center gap-2.5"><Mark :company="props.logo ? undefined : name" :image="props.logo" size="md" class="!size-7" /><span class="text-lg-semibold text-ink-gray-9">{{ name }}</span></RouterLink>
          <nav v-if="groups[0].items.length > 1" class="flex h-14 items-center gap-6">
            <RouterLink v-for="n in groups[0].items" :key="n.to" :to="n.to" class="relative flex h-full items-center text-base transition-colors hover:text-ink-gray-9" :class="isActive(n) ? 'text-ink-gray-9 after:absolute after:inset-x-0 after:bottom-[-1px] after:h-0.5 after:bg-surface-gray-10' : 'text-ink-gray-6'">{{ n.label }}</RouterLink>
          </nav>
          <div class="ms-auto flex items-center gap-3">
            <slot name="actions" />
            <Dropdown v-if="user" :options="account" align="end"><Button variant="ghost" class="!rounded-full !p-0" :label="`Account: ${user.name}`"><template #icon><Mark :person="user.name" class="!size-7" /></template></Button></Dropdown>
          </div>
        </div>
      </header>
      <main class="flex min-h-0 flex-1 flex-col"><RouterView /></main>
    </div>
    <DesktopShell v-else-if="desktop" :scroll="false">
      <template #sidebar>
        <Sidebar width="14rem" class="border-e border-outline-gray-1">
          <SidebarHeader :title="name" :subtitle="sub" :logo="brand" />
          <ScrollArea class="min-h-0 flex-1" viewport-class="px-2 pt-1 pb-6">
            <SidebarItem v-if="search" label="Search" icon="lucide-search" class="mb-0.5" :on-click="() => (searching = true)"><template #suffix><span class="me-2 text-sm text-ink-gray-4">⌘K</span></template></SidebarItem>
            <div v-for="(g, i) in groups" :key="g.label || i" :class="g.label && 'mt-5'">
              <h2 v-if="g.label" class="mb-1.5 px-2 text-sm text-ink-gray-5">{{ g.label }}</h2>
              <div class="space-y-0.5">
                <SidebarItem v-for="n in g.items" :key="n.to" :label="n.label" :icon="n.icon" :route="n.to" :active="isActive(n)" :suffix="n.count !== undefined ? String(n.count) : undefined">
                  <template v-if="n.company || n.person" #prefix><Mark :company="n.company" :person="n.person" size="sm" class="!size-4" /></template>
                </SidebarItem>
              </div>
            </div>
          </ScrollArea>
          <div class="space-y-0.5 border-t border-outline-gray-1 p-2">
            <div v-if="usage" class="px-2 pt-1.5 pb-2"><Progress :value="usage.value" size="sm" /><p class="mt-2 text-sm text-ink-gray-6">{{ usage.label }}</p></div>
            <SidebarItem v-for="n in bottom" :key="n.to" :label="n.label" :icon="n.icon" :route="n.to" :active="isActive(n)" />
            <Dropdown v-if="user" :options="account" side="top" match-trigger-width>
              <Button variant="ghost" class="!h-10 w-full !px-1.5 text-start [&>span:nth-child(2)]:min-w-0 [&>span:nth-child(2)]:flex-1">
                <template #prefix><Mark :person="user.name" /></template>
                <span class="block truncate text-sm-medium text-ink-gray-8">{{ user.name }}</span>
                <span v-if="user.sub" class="mt-0.5 block truncate text-xs text-ink-gray-5">{{ user.sub }}</span>
                <template #suffix><span class="lucide-chevrons-up-down size-3.5 text-ink-gray-5" aria-hidden="true" /></template>
              </Button>
            </Dropdown>
          </div>
        </Sidebar>
      </template>
      <RouterView />
    </DesktopShell>

    <MobileShell v-else>
      <div class="flex h-full flex-col">
        <!-- Under a top nav a page has no bar of its own, so the brand stands here. With more pages than tabs it opens them all. -->
        <header v-if="top && !onProfile" class="flex h-12 shrink-0 items-center gap-2 border-b border-outline-gray-1 px-3">
          <component :is="hidden ? 'button' : RouterLink" v-bind="hidden ? { type: 'button', 'aria-haspopup': 'dialog', 'aria-expanded': menu, onClick: openMenu } : { to: '/' }" class="flex min-w-0 items-center gap-2">
            <Mark :company="props.logo ? undefined : name" :image="props.logo" size="md" /><span class="truncate text-lg-semibold text-ink-gray-9">{{ name }}</span><span v-if="hidden" class="lucide-chevron-down size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
          </component>
          <div class="ms-auto flex shrink-0 items-center gap-2">
            <Button v-if="search" variant="ghost" icon="lucide-search" label="Search" @click="searching = true" />
            <slot name="actions" />
            <Dropdown v-if="user && !tabbed" :options="account" align="end"><Button variant="ghost" class="!rounded-full !p-0" :label="`Account: ${user.name}`"><template #icon><Mark :person="user.name" class="!size-7" /></template></Button></Dropdown>
          </div>
        </header>
        <Profile v-if="user && onProfile" :user="user" :items="bottom ?? []" />
        <RouterView v-else />
      </div>
      <!-- One page has no other to go to. -->
      <template v-if="tabbed" #nav>
        <MobileNav class="select-none [&_a]:[-webkit-touch-callout:none]" v-on="hold.press" @click.capture="hold.click">
          <MobileNavItem v-for="n in tabs" :key="n.to" :label="n.label" :icon="n.icon ?? 'lucide-circle'" :route="n.to" :active="!onProfile && isActive(n)" @click="onProfile && router.push(n.to)" />
          <MobileNavItem v-if="user" label="Profile" :active="onProfile || isFoot" @click="onProfile || router.push(profile)">
            <template #default="{ active }"><span class="grid size-6 place-items-center rounded-full" :class="active && 'ring-2 ring-outline-gray-5'"><Mark :person="user.name" size="md" /></span></template>
          </MobileNavItem>
        </MobileNav>
        <MenuSheet v-model:open="menu" :pages="menuPages" :groups="groups.slice(1)" :is-active="(n) => !onProfile && isActive(n)" />
      </template>
    </MobileShell>
    <SearchSheet v-if="search && !desktop" v-model:open="searching" :groups="found" />
    <Search v-if="search && desktop && searching" v-model:open="searching" :groups="found" />
  </div>
</template>
