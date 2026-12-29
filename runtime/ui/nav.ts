export type NavItem = { label: string; to: string; icon?: string; count?: number | string; company?: string; person?: string }
export type NavGroup = { label: string; items: NavItem[] }
/** A row of the phone's sheets. */
export const SHEET_ROW = 'flex h-11 w-full items-center gap-3 rounded-4 px-3 text-start text-base text-ink-gray-8 active:bg-surface-gray-2'
