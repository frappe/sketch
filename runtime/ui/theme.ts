import { computed, h } from 'vue'
import { useColorScheme } from 'frappe-ui'

const THEMES = [['Light', 'light', 'lucide-sun'], ['Dark', 'dark', 'lucide-moon'], ['System', 'system', 'lucide-monitor']] as const

/** The three themes as menu rows, and the one picked. */
export function useTheme() {
  const { colorScheme, setColorScheme } = useColorScheme()
  const themes = computed(() => THEMES.map(([label, value, icon]) => ({ label, icon, selected: colorScheme.value === value, onClick: () => setColorScheme(value) })))
  return { themes, now: computed(() => themes.value.find((t) => t.selected) ?? themes.value[2]) }
}

/** The account's menu in a bar or a sidebar: the themes, with a check on the one picked, and Log out. */
export function useAccountMenu() {
  const { themes } = useTheme()
  const check = ({ selected }: { selected?: boolean }) => (selected ? h('span', { class: 'lucide-check size-4 shrink-0 text-ink-gray-7' }) : null)
  return computed(() => [
    { label: 'Theme', icon: 'lucide-sun-moon', submenu: themes.value.map((t) => ({ ...t, slots: { suffix: check } })) },
    { label: 'Log out', icon: 'lucide-log-out' },
  ])
}
