import { computed } from 'vue'
import { useColorScheme } from 'frappe-ui'

const THEMES = [['Light', 'light', 'lucide-sun'], ['Dark', 'dark', 'lucide-moon'], ['System', 'system', 'lucide-monitor']] as const

/** The three themes as menu rows, and the one picked. */
export function useTheme() {
  const { colorScheme, setColorScheme } = useColorScheme()
  const themes = computed(() => THEMES.map(([label, value, icon]) => ({ label, icon, selected: colorScheme.value === value, onClick: () => setColorScheme(value) })))
  return { themes, now: computed(() => themes.value.find((t) => t.selected) ?? themes.value[2]) }
}
