/**
 * The tab My prototypes opens on when the address names none (`PrototypesScreen.vue`).
 *
 * Mine, unless the person has nothing of their own: then the first place that has something. What people shared with
 * them comes before what is shared with their whole organisation.
 */
export type Tab = 'all' | 'mine' | 'shared' | 'organisation'

export function landingTab(counts: { mine: number; shared: number; organisation: number }): Tab {
  if (counts.mine) return 'mine'
  if (counts.shared) return 'all'
  return counts.organisation ? 'organisation' : 'mine'
}
