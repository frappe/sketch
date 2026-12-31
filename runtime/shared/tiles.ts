// A canvas tile in words, for the lists and prompts of the Viewer shell and of the Canvas.
import type { TileRef, TileSpot, TileTarget } from './protocol'

export type { TileRef, TileSpot, TileTarget }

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
