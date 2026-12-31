<script setup lang="ts">
/**
 * Settings: a dialog with a sidebar. Account holds Profile, Organisation and Appearance, Sketch holds Agents.
 *
 * On a phone it is a bottom sheet: first the sidebar, as a list, then the panel picked, with a Back button. The panel is
 * drawn once and moved between the two (`setHost`), so turning a phone on its side keeps the panel and what was typed.
 *
 * Mounted once in `App.vue`, signed in only. The gear in the top bar opens it (`openSettings`), and so does a link to
 * `/settings` or `/settings?tab=profile|organisation|appearance|agents`: that address draws the gallery (`router.ts`) and this opens
 * over it, on a phone straight on the panel it names. Closing the dialog leaves the address, so Back and a reload do not bring it up again.
 */
import { computed, nextTick, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Avatar,
  Button,
  SettingsContent,
  SettingsDialog,
  SettingsNavGroup,
  SettingsNavItem,
  SettingsPanel,
  SettingsSidebar,
} from 'frappe-ui'
import SettingsAgents from './SettingsAgents.vue'
import SettingsAppearance from './SettingsAppearance.vue'
import SettingsOrganisation from './SettingsOrganisation.vue'
import SettingsProfile from './SettingsProfile.vue'
import {
  SETTINGS_GROUPS,
  SETTINGS_PANELS,
  isSettingsTab,
  openSettings,
  settingsList,
  settingsOpen,
  settingsTab,
} from '../settings'
import type { SettingsTab } from '../settings'
import { membersShown } from '../organisationPeople'
import { connectedAgents, session } from '../store'
import AppDialog from '../../../runtime/shared/AppDialog.vue'
import { backSettled } from '../../../runtime/shared/backCloses'
import { phone } from '../../../runtime/shared/phone'

const route = useRoute()
const router = useRouter()
const organisationMembers = computed(() => membersShown.value || session.data?.organisation_members || 0)
/** How many agent apps use this Sketch, and how many people are in the organisation: the one on screen, or the one its
    panel opens on. Nothing at 0: First use already says so in the panel. */
const counts = computed(() => ({ agents: connectedAgents.value.length, organisation: organisationMembers.value }))
const countOf = (tab: SettingsTab): number => counts.value[tab as keyof typeof counts.value] ?? 0

const PANELS = {
  profile: SettingsProfile,
  organisation: SettingsOrganisation,
  appearance: SettingsAppearance,
  agents: SettingsAgents,
}
const title = computed(() => SETTINGS_PANELS.find((panel) => panel.value === settingsTab.value)?.title)

/** Where the open panel is drawn: in the dialog, or in the sheet. */
const host = shallowRef<HTMLElement | null>(null)
function setHost(element: unknown): void {
  if (element) return void (host.value = element as HTMLElement)
  // At a phone's width the dialog goes and the sheet comes in one update. With neither, the panel is closed.
  void nextTick(() => {
    if (!host.value?.isConnected) host.value = null
  })
}
// The panel that was on screen stays on screen. Without this a window made narrow would go to the list.
watch(phone, (now) => now && settingsOpen.value && (settingsList.value = false), { flush: 'sync' })

function openPanel(tab: SettingsTab): void {
  settingsTab.value = tab
  settingsList.value = false
}

watch(
  () => route.fullPath,
  () => {
    if (route.path !== '/settings') return
    const tab = route.query.tab
    openSettings(isSettingsTab(tab) ? tab : undefined)
  },
  { immediate: true },
)

watch(settingsOpen, async (open) => {
  if (open || route.path !== '/settings') return
  await backSettled()
  if (!settingsOpen.value && route.path === '/settings') void router.replace('/')
})

/**
 * Focus can stay on the item the dialog opened on after another one is chosen, and its ring then reads as a second
 * selection. So an inactive tab drops focus after a change, and every tab drops it once the dialog has opened.
 */
function dropStaleFocus(all: boolean): void {
  const el = document.activeElement as HTMLElement | null
  if (el?.matches?.('[role="tab"]') && (all || el.getAttribute('data-state') !== 'active')) el.blur()
}
watch(settingsTab, async () => {
  await nextTick()
  dropStaleFocus(false)
})
watch(
  settingsOpen,
  async (open) => {
    if (!open) return
    await nextTick()
    // The dialog moves focus to its first tab itself once the open transition starts, after the tick.
    // Wait that out so the blur below lands after it. It can go once the dialog stops focusing a tab.
    await new Promise((resolve) => setTimeout(resolve, 50))
    dropStaleFocus(true)
  },
  { immediate: true },
)
</script>

<template>
  <!-- No keyboard shortcut: the library's Mod+Shift+, would be the only shortcut in Sketch, and nothing teaches it. -->
  <SettingsDialog
    v-if="!phone"
    v-model:open="settingsOpen"
    v-model:tab="settingsTab"
    :keyboard-shortcut="false"
    size="3xl"
  >
    <SettingsSidebar>
      <SettingsNavGroup v-for="group in SETTINGS_GROUPS" :key="group" :label="group">
        <SettingsNavItem
          v-for="panel in SETTINGS_PANELS.filter((one) => one.group === group)"
          :key="panel.value"
          :value="panel.value"
        >
          <template #prefix>
            <Avatar
              v-if="!panel.icon"
              :image="session.data?.user_image"
              :label="session.data?.full_name"
              size="xs"
            />
            <span v-else aria-hidden="true" class="size-4 shrink-0 text-ink-gray-6" :class="panel.icon" />
          </template>
          {{ panel.title }}
          <template v-if="countOf(panel.value)" #suffix>
            <span class="text-p-sm text-ink-gray-5">{{ countOf(panel.value) }}</span>
          </template>
        </SettingsNavItem>
      </SettingsNavGroup>
    </SettingsSidebar>

    <SettingsContent class="min-w-0">
      <SettingsPanel v-for="panel in SETTINGS_PANELS" :key="panel.value" class="min-w-0" :value="panel.value">
        <div class="flex shrink-0 items-center justify-between gap-4 px-5 pt-6 sm:px-10 sm:pt-8">
          <h2 class="text-lg font-semibold text-ink-gray-8">{{ panel.title }}</h2>
          <Button
            class="-mr-2"
            icon="lucide-x"
            label="Close"
            theme="gray"
            variant="ghost"
            @click="settingsOpen = false"
          />
        </div>

        <div class="min-h-0 min-w-0 flex-1 overflow-y-auto px-5 pb-10 pt-3 sm:px-10">
          <div v-if="panel.value === settingsTab" :ref="setHost" />
        </div>
      </SettingsPanel>
    </SettingsContent>
  </SettingsDialog>

  <template v-else>
    <AppDialog v-model:open="settingsOpen" title="Settings">
      <nav aria-label="Settings" class="-mx-2 space-y-4">
        <section v-for="group in SETTINGS_GROUPS" :key="group">
          <h3 class="px-2 pb-1 text-p-sm text-ink-gray-5">{{ group }}</h3>
          <button
            v-for="panel in SETTINGS_PANELS.filter((one) => one.group === group)"
            :key="panel.value"
            class="flex h-12 w-full items-center gap-3 rounded-6 px-2 text-left text-lg text-ink-gray-8 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 active:bg-surface-gray-2"
            type="button"
            @click="openPanel(panel.value)"
          >
            <span class="flex size-6 shrink-0 items-center justify-center">
              <Avatar
                v-if="!panel.icon"
                :image="session.data?.user_image"
                :label="session.data?.full_name"
                size="sm"
              />
              <span v-else aria-hidden="true" class="size-5 text-ink-gray-6" :class="panel.icon" />
            </span>
            <span class="min-w-0 flex-1 truncate">{{ panel.title }}</span>
            <span v-if="countOf(panel.value)" class="text-p-base text-ink-gray-5">{{ countOf(panel.value) }}</span>
            <span aria-hidden="true" class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" />
          </button>
        </section>
      </nav>
    </AppDialog>

    <!-- Opens over the list, so it is a page in the same sheet. Leaving it is going back to the list. -->
    <AppDialog :open="settingsOpen && !settingsList" :title="title" @update:open="settingsList = true">
      <!-- A panel's own space on top is for the dialog, where its title stands closer. -->
      <div :ref="setHost" class="-mt-3" />
    </AppDialog>
  </template>

  <Teleport v-if="host" :to="host"><component :is="PANELS[settingsTab]" /></Teleport>
</template>

<style>
/* SettingsDialog sets its own size on an inner element and has no prop for it. It is up to 860px high, and here a fixed
   panel, capped on short windows. */
.dialog-content > [data-orientation='vertical'] {
  height: min(560px, calc(100vh - 4rem));
  min-height: 0;
}
</style>
