export type Tab = 'all' | 'mine' | 'shared'

/**
 * The tab My prototypes opens on when the address names none (`PrototypesScreen.vue`): Mine, or All for a person with
 * nothing of their own but something shared with them.
 */
export function landingTab(counts: { mine: number; shared: number }): Tab {
  return !counts.mine && counts.shared ? 'all' : 'mine'
}
