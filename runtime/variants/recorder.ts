// What the recorder (runtime/record) asks of this module: every set and option there is, what is on the page now, one of
// them chosen before the page draws, and a dialog the page keeps closed held open.
import type { VNode } from 'vue'
import { closedDialogs, holdOpen } from './dialogs'
import { extras, mergeOptions } from './extras'
import { reach, tagsNow } from './hosts'
import { choices, currentOf, forced, humanise, idOf, ofStates, rowOf, sets, slugOf, stateOf, states, stateValues, type DState, type Opt, type VSet } from './state'

// `row` is the set, however many pages draw it (state.ts rowOf). `name` is null for one bound to a name only a render knows.
export type Listed = { row: string; name: string | null; file: string; options: Opt[] }
export type Mounted = { row: string; key: string; path: string; name: string; file: string; page: boolean; current: string; options: Opt[]; elements: Element[]; shows: boolean }
export type Declared = { id: string; key: string; name: string; path: string; options: string[]; value: string; kind: 'state' | 'role'; of: string }

const listed = (name: string | null, file: string, slots: string[], more: { wrapper?: boolean; default?: string; branches?: string }): Listed => ({
  row: name === null ? `${file}::` : `${file}::${slugOf(name)}`,
  name,
  file,
  options: mergeOptions(slots.map((value) => ({ value, label: humanise(value) })), { name: name ?? '', wrapper: false, file, ...more }),
})

const declared = (s: DState, value: string): Declared => ({ id: idOf(s.path, s.key), key: s.key, name: s.label, path: s.path, options: [...s.options], value, kind: s.kind ?? 'state', of: s.of ?? '' })

// Of a tag drawn many times, the first copy that shows: a page may hold one for a phone too, hidden.
const shown = (s: VSet) => s.copies.map((c) => c()).find((els) => els.some(shows)) ?? s.elements()
// One without a box of its own (display: contents) shows when something in it does.
export const shows = (e: Element): boolean => e.getClientRects().length > 0 || [...e.children].some(shows)

const root = () => (document.getElementById('app') as unknown as { _vnode?: VNode } | null)?._vnode

export const recorder = {
  // Every set the source writes, then every component a teammate made an option for (index.ts wrapComponent).
  all(): Listed[] {
    const out = tagsNow().map((t) => listed(t.name, t.file, t.slots, { default: t.default, branches: t.branches }))
    for (const file of new Set(extras.map((e) => e.component).filter(Boolean))) out.push(listed(humanise(file.split('/').pop()!.replace(/\.vue$/, '')), file, ['original'], { wrapper: true }))
    return out.filter((s, i) => out.findIndex((o) => o.row === s.row) === i)
  },
  // True when a page of this file can draw the other one.
  reaches: (file: string, to: string) => reach(file).has(to),
  mounted: (): Mounted[] =>
    sets.map((s) => {
      const elements = shown(s)
      return { row: rowOf(s), key: s.key, path: s.path, name: s.name, file: s.file, page: s.page(), current: currentOf(s) ?? '', options: s.options(), elements, shows: elements.some(shows) }
    }),
  states: (): Declared[] => [
    ...Object.values(states).map((s) => declared(s, stateOf(s))),
    ...Object.values(ofStates).map((s) => declared(s, stateValues[idOf(s.path, s.key)] ?? s.options[0])),
  ],
  // From here on, in every page drawn until the next `forget`.
  choose: (row: string, value: string) => void (forced[row] = value),
  // The same on the page as it is, as the Demo pill does it.
  pick(row: string, value: string) {
    forced[row] = value
    for (const s of sets) if (rowOf(s) === row) choices[idOf(s.path, s.key)] = value
  },
  set: (id: string, value: string) => void (stateValues[id] = value),
  // The closed dialogs of the page, as what opens each and keeps it open.
  dialogs: (): (() => void)[] => closedDialogs(root()).map((d) => () => holdOpen(d)),
}
