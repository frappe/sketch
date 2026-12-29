export type Tab = 'all' | 'prototypes' | 'pages' | 'shared'

const TABS: readonly unknown[] = ['prototypes', 'pages', 'shared'] satisfies Tab[]

/** The tab `?tab=` names. All for none, and for an old `?tab=mine`, from before Pages had a tab of their own. */
export function tabFrom(named: unknown): Tab {
  return TABS.includes(named) ? (named as Tab) : 'all'
}
