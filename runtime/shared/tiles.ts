// A canvas tile in words, for the lists and prompts of the Viewer shell and of the Canvas, and whether it is still there.
import type { CanvasPage, TileRef, TileSpot, TileTarget } from './protocol'

export type { TileRef, TileSpot, TileTarget }
// The `of` a state's key ends in, as a slug, or '' for a page state.
export const ofOfKey = (key: string) => (key.includes('@') ? key.slice(key.indexOf('@') + 1) : '')

// Whether the canvas still has this tile, by the pages it found: null until they are known.
export function tileExists(pages: CanvasPage[] | null, spot: TileSpot): boolean | null {
  if (!pages) return null
  if (spot.tile.kind === 'step') return pages.some((p) => p.steps?.some((f) => f.key === spot.tile.groupKey && f.options.includes(spot.tile.option)))
  const at = spotOn(pages, spot)
  const p = pages.find((x) => x.path === at.route)
  if (!p) return false
  const { kind, groupKey, option } = at.tile
  if (kind === 'default') return true
  if (kind === 'set') return !!p.sets.find((s) => s.key === groupKey)?.options.includes(option)
  if (p.states.find((s) => s.key === groupKey)?.options.slice(1).includes(option)) return true
  // A component state's key ends in its set and option, "state@supplier-card-compact": it stands while that option does.
  const of = ofOfKey(groupKey)
  return !!of && p.ofs.includes(of)
}

// The spot on the route its tile is drawn on now. A set is listed on one page, however many draw it (runtime/map/spots.ts
// pagesOf), so a pin made on another page's tile of it, or of one of its component states, is on that page.
function spotOn(pages: CanvasPage[], spot: TileSpot): TileSpot {
  const p = pages.find((x) => x.path === spot.route)
  if (spot.tile.kind === 'default' || spot.tile.kind === 'step' || (p && lists(p, spot.tile))) return spot
  const { groupKey } = spot.tile
  // A component state goes with its set: the page whose set drawn here has that option.
  const of = spot.tile.kind === 'state' && ofOfKey(groupKey)
  const host =
    spot.tile.kind === 'set'
      ? pages.find((x) => x.sets.some((s) => s.key === groupKey && s.also?.includes(spot.route)))
      : of && pages.find((x) => x.ofs.includes(of) && x.sets.some((s) => s.also?.includes(spot.route)))
  return host ? { ...spot, route: host.path } : spot
}

const lists = (p: CanvasPage, tile: TileRef) =>
  tile.kind === 'set'
    ? p.sets.some((s) => s.key === tile.groupKey)
    : p.states.some((s) => s.key === tile.groupKey) || p.ofs.includes(ofOfKey(tile.groupKey))

// The tile in plain words, the way the agent reads it: "Canvas · Overview › Spend summary › option Donut".
// Mirrors sketch/comments.py `where_of`.
export function whereOf(spot: TileSpot): string {
  const { tile } = spot
  const say = (v: string) => (v || '').split(/\s+/).filter(Boolean).join(' ')
  const page = say(tile.page) || say(spot.route)
  const option = say(tile.optionLabel) || say(tile.option)
  const group = say(tile.group) || say(tile.groupKey)
  const parts =
    tile.kind === 'set'
      ? [page, group, `option ${option}`]
      : tile.kind === 'state'
        ? [page, ...(group && group.toLowerCase() !== 'state' ? [group] : []), `state ${option}`]
        : tile.kind === 'step'
          ? [page, group, `step ${option}`]
          : [page, 'default']
  return 'Canvas · ' + parts.filter(Boolean).join(' › ')
}

// The tile's name inside its page, for a list row: "Spend summary › Donut", or just the option when the page is clear.
export function tileLabel(tile: TileRef, short = false): string {
  if (tile.kind === 'default') return 'Default'
  if (tile.kind === 'state' || short) return tile.optionLabel || tile.option
  return `${tile.group || tile.groupKey} › ${tile.optionLabel || tile.option}`
}
