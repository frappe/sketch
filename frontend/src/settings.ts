/**
 * Settings is a dialog over whatever screen is open (`AppSettings.vue`), not a page. On a phone it is a bottom sheet,
 * where the sidebar is a list of its own and each panel is a page behind it.
 *
 * The gear in the top bar opens it on Profile, or on a phone on that list, and so does a plain `/settings`. A link to
 * `/settings?tab=<panel>` opens it too, over the gallery, so the address the MCP server and About send people to still
 * works (`router.ts`, the `/settings` route).
 */
import { ref } from 'vue'

export type SettingsTab = 'profile' | 'organisation' | 'appearance' | 'agents'

/** The sidebar's groups, in order. A panel's `group` must be one of these. */
export const SETTINGS_GROUPS = ['Account', 'Sketch'] as const

export interface SettingsPanelInfo {
  value: SettingsTab
  title: string
  /** A lucide class for the sidebar, or '' for Profile, which shows the person's own Avatar there. */
  icon: string
  group: (typeof SETTINGS_GROUPS)[number]
}

export const SETTINGS_PANELS: SettingsPanelInfo[] = [
  { value: 'profile', title: 'Profile', icon: '', group: 'Account' },
  { value: 'organisation', title: 'Organisation', icon: 'lucide-building-2', group: 'Account' },
  { value: 'appearance', title: 'Appearance', icon: 'lucide-sun-moon', group: 'Account' },
  { value: 'agents', title: 'Agents', icon: 'lucide-plug', group: 'Sketch' },
]

export const DEFAULT_SETTINGS_TAB: SettingsTab = 'profile'

export const settingsOpen = ref(false)
export const settingsTab = ref<SettingsTab>(DEFAULT_SETTINGS_TAB)
/** On a phone: the list of panels is on screen, and none of them. */
export const settingsList = ref(false)

export function isSettingsTab(value: unknown): value is SettingsTab {
  return SETTINGS_PANELS.some((panel) => panel.value === value)
}

/** Open it on one panel. With none named, on the first, or on a phone on the list. */
export function openSettings(tab?: SettingsTab): void {
  settingsTab.value = tab ?? DEFAULT_SETTINGS_TAB
  settingsList.value = !tab
  settingsOpen.value = true
}
