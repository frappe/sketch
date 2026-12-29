// What the comments and the notes know of the Canvas (runtime/map), and the Demo picks of the live page.
//
// The Canvas is a page of its own. It fills `canvas` as it opens (runtime/map/talk.ts); on the live page, which has no
// tiles, it stays as it is here.
import { shallowReactive } from 'vue'
import { page, post } from './frame'
import { picksShownIn, type DemoPick } from '../shared/picks'
import type { TileSpot } from '../shared/tiles'

export const canvas = shallowReactive({
	open: false,
	// Whether a pinned tile is still there, null while that is not known.
	exists: (_spot: TileSpot): boolean | null => null,
})

// A route record's name the way the canvas gives it: the frame sends each page's title (Shell's memory router).
export const titleOfRoute = (r: { meta?: { title?: string }; path: string }) => r.meta?.title ?? r.path

// The Demo picks: on show when the frame's Demo shows them; putting them back is the frame's to do.
export const picksShown = (picks: DemoPick[] | undefined) => picksShownIn(page.demo, picks)
export function applyPicks(picks: DemoPick[] | undefined) {
	post('picks:apply', { picks: (picks ?? []).map(({ kind, path, key, option }) => ({ kind, path, key, option })) })
}
