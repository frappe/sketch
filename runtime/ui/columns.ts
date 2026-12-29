// What a DataTable's columns are, and how wide each one is drawn.
import type { Tone } from './tones'

export type Row = Record<string, any>
export type ColumnType = 'text' | 'person' | 'people' | 'company' | 'status' | 'tag' | 'icon' | 'number' | 'money' | 'date' | 'progress' | 'priority' | 'tags' | 'stage'
export type Column = {
  key: string; label: string
  /** How the value draws. The first column is the title: give it `mark` and `sub`. */
  type?: ColumnType
  mark?: (row: Row) => { person?: string; company?: string; icon?: string; image?: string; tone?: Tone }
  /** Second line under the title. */
  sub?: (row: Row) => string
  icon?: string | ((row: Row) => string); tone?: (row: Row) => Tone | undefined
  format?: (value: any, row: Row) => string
  sortable?: boolean; width?: string
  /** For progress: what counts as full. The value then reads "3/12". Without it the value is a percentage. */
  max?: (row: Row) => number
  /** Keep this column on a phone, beside the title. One column at most. Left out, `onPhone` picks one. */
  phone?: boolean
}

// A phone shows no headings, so these are the ones that say what they are without one.
const CLEAR_ALONE: ColumnType[] = ['status', 'stage', 'progress', 'money']
/** The column that stays beside the title on a phone: the one asked for, or the state, or how far, or how much. */
export function onPhone(columns: Column[]) {
  const asked = columns.find((c) => c.phone)
  if (asked) return asked
  for (const type of CLEAR_ALONE) {
    const found = columns.find((c) => c.type === type)
    if (found) return found
  }
}

type Size = {
  /** Its width when there is room, in rem. */
  min: number
  /** Its share of the room that is left, in fr. Left out, it stays at `min`. */
  grow?: number
  /** How far its text may shorten when there is no room. Left out, it never gives up any. */
  floor?: number
  /** What stands before the words: a face, a dot. */
  beside?: number
  /** Figures and dates line up at the end, and are never cut. */
  right?: boolean
}
const TITLE: Size = { min: 14, grow: 2, floor: 10 }
const SIZES: Record<ColumnType, Size> = {
  text: { min: 7, grow: 1, floor: 5.5 },
  person: { min: 9, grow: 1, floor: 7, beside: 1.75 },
  company: { min: 9, grow: 1, floor: 7, beside: 1.75 },
  people: { min: 6 },
  status: { min: 7.5, grow: 0.8, floor: 6, beside: 1 },
  stage: { min: 7.5, grow: 0.8, floor: 6, beside: 1.5 },
  tag: { min: 7, grow: 0.8, floor: 5.5, beside: 1 },
  tags: { min: 9, grow: 1 },
  icon: { min: 7, grow: 0.8, floor: 5.5 },
  number: { min: 6.5, grow: 0.5, floor: 4, right: true },
  money: { min: 6.5, grow: 0.6, floor: 4.5, right: true },
  date: { min: 6, grow: 0.6, floor: 4, right: true },
  progress: { min: 8, grow: 0.9 },
  priority: { min: 7 },
}
// A type with no way to draw it is text. DataTable says so to `check`.
export const isKnown = (c: Column) => !c.type || c.type in SIZES
const sizeOf = (c: Column) => SIZES[c.type ?? 'text'] ?? SIZES.text
export const isRight = (c: Column) => !!sizeOf(c).right

const longest = (words: unknown[]) => Math.max(0, ...words.map((w) => String(w ?? '').length))
/** The room a column's content asks for, in rem, from its longest words. */
function wants(c: Column, rows: Row[], text: (c: Column, r: Row) => string, title: boolean) {
  const { right, beside = c.icon ? 1.5 : 0 } = sizeOf(c)
  const words = longest(rows.map((r) => text(c, r))) * (right ? 0.56 : 0.49) + beside
  return title ? Math.min(24, Math.max(words, c.sub ? longest(rows.map((r) => c.sub!(r))) * 0.44 : 0) + (c.mark ? 2.75 : 0)) : Math.min(14, words)
}

/**
 * The grid track of each column. Widths follow the content. When the columns do not all fit in `room` (in rem, left
 * out while it is not known), first the empty room goes, then the longest text shortens down to its floor (a figure or a date
 * never does), and only then does the table run past its box. A column's own `width` is kept as it is written.
 */
export function tracks(columns: Column[], rows: Row[], text: (c: Column, r: Row) => string, room?: number): string[] {
  const some = rows.slice(0, 60)
  const list = columns.map((c, i) => {
    if (c.width) { const min = +(/^(?:minmax\()?([\d.]+)rem/.exec(c.width)?.[1] ?? 0); return { min, full: min, floor: min } }
    const size = i ? sizeOf(c) : TITLE
    // Never narrower than its own heading, so a right-aligned heading cannot slide off its figures.
    const min = i ? Math.max(size.min, c.label.length * 0.45 + 1.25) : size.min
    if (!size.floor) return { min, full: min, floor: min, grow: size.grow }
    const floor = Math.max(size.floor, c.label.length * 0.42 + (c.sortable ? 1.25 : 0.25))
    const full = Math.max(floor, wants(c, some, text, !i))
    return { min: Math.max(min, full), full, floor: isRight(c) ? full : floor, grow: size.grow }
  })
  let over = room === undefined ? 0 : list.reduce((n, c) => n + c.min, 0) - room
  for (const to of ['full', 'floor'] as const) {
    const spare = list.reduce((n, c) => n + c.min - c[to], 0)
    if (over <= 0 || !spare) continue
    const share = Math.min(1, over / spare)
    for (const c of list) c.min -= (c.min - c[to]) * share
    over -= spare
  }
  return list.map((c, i) => { const min = `${c.min.toFixed(2)}rem`; return columns[i].width ?? (c.grow ? `minmax(${min},${c.grow}fr)` : min) })
}
