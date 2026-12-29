<script setup lang="ts">
/**
 * Settings: a dialog with a sidebar. Account holds Profile, Organisation and Appearance, Sketch holds Agents.
 *
 * Mounted once in `App.vue`, signed in only. The gear in the top bar opens it (`openSettings`), and so does a link to
 * `/settings` or `/settings?tab=profile|organisation|appearance|agents`: that address draws the gallery (`router.ts`) and this opens
 * over it. Closing the dialog leaves the address, so Back and a reload do not bring it up again.
 */
import { computed, nextTick, watch } from 'vue'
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
  DEFAULT_SETTINGS_TAB,
  SETTINGS_GROUPS,
  SETTINGS_PANELS,
  isSettingsTab,
  openSettings,
  settingsOpen,
  settingsTab,
} from '../settings'
import { membersShown } from '../organisationPeople'
import { connectedAgents, session } from '../store'

const route = useRoute()
const router = useRouter()
const organisationMembers = computed(() => membersShown.value || session.data?.organisation_members || 0)

watch(
  () => route.fullPath,
  () => {
    if (route.path !== '/settings') return
    const tab = route.query.tab
    openSettings(isSettingsTab(tab) ? tab : DEFAULT_SETTINGS_TAB)
  },
  { immediate: true },
)

watch(settingsOpen, (open) => {
  if (!open && route.path === '/settings') void router.replace('/')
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
  <SettingsDialog v-model:open="settingsOpen" v-model:tab="settingsTab" :keyboard-shortcut="false" size="3xl">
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
          <!-- How many agent apps use this Sketch. Nothing at 0: First use already says so in the panel. -->
          <template v-if="panel.value === 'agents' && connectedAgents.length" #suffix>
            <span class="text-p-sm text-ink-gray-5">{{ connectedAgents.length }}</span>
          </template>
          <!-- How many people are in the one on screen, or in the one the panel opens on. Nothing before there is one. -->
          <template v-else-if="panel.value === 'organisation' && organisationMembers" #suffix>
            <span class="text-p-sm text-ink-gray-5">{{ organisationMembers }}</span>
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
          <SettingsAgents v-if="panel.value === 'agents'" />
          <SettingsProfile v-else-if="panel.value === 'profile'" />
          <SettingsOrganisation v-else-if="panel.value === 'organisation'" />
          <SettingsAppearance v-else />
        </div>
      </SettingsPanel>
    </SettingsContent>
  </SettingsDialog>
</template>

<style>
/* SettingsDialog sets its own size on an inner element and has no prop for it. On a phone it is as wide as the screen,
   which is wider than the dialog, so the dialog slid sideways under a finger or a focused button. From sm up it is up to
   860px high, and here a fixed panel, capped on short windows. */
@media (max-width: 639px) {
  .dialog-content > [data-orientation='vertical'] {
    width: 100%;
  }
}
@media (min-width: 640px) {
  .dialog-content > [data-orientation='vertical'] {
    height: min(560px, calc(100vh - 4rem));
    min-height: 0;
  }
}
</style>
