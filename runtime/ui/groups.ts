import { missing } from './formats'

const plain = (value: any) => (missing(value) ? null : value)

/** Items under the listed groups, in that order. A value no group lists heads its own at the end ("Other" when there is none), so no item goes missing. */
export function intoGroups<T, G extends { value: any; label?: string }>(items: T[], groups: G[], of: (item: T) => any) {
  const listed = new Set(groups.map((g) => plain(g.value)))
  const rest = [...new Set(items.map((item) => plain(of(item))))].filter((value) => !listed.has(value))
  return [...groups, ...rest.map((value) => ({ value, label: value === null ? 'Other' : undefined }) as G)]
    .map((g) => ({ ...g, label: g.label ?? String(g.value), items: items.filter((item) => plain(of(item)) === plain(g.value)) }))
    .filter((g) => g.items.length)
}
