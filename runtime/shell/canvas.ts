// What the comments, the notes and the option actions know of the Canvas (runtime/map), and the Demo picks of the live page.
//
// The Canvas is a page of its own. It fills `canvas` from its recording (runtime/map/options.ts); on the live page, which
// has no tiles, it stays empty.
import { shallowReactive } from 'vue'
import { page, post } from './frame'
import { picksShownIn, type DemoPick } from '../shared/picks'
import type { TileSpot } from '../shared/tiles'
import type { CanvasPage } from '../shared/protocol'

// A tile of an option: the spot it is, its `<Variants>` and how many options that has, for the option actions (deleting.ts).
export type ShellTile = {
	id: string
	spot: TileSpot
	label: string
	isDefault: boolean
	author: string
	setName: string
	setFile: string
	setCount: number
	// How many options are drawn as this one's branches.
	branches: number
}

export const canvas = shallowReactive({
	open: false,
	// The pages with their sets and states, for telling whether a pinned tile is still there. Null until they are known.
	model: null as CanvasPage[] | null,
	tiles: [] as ShellTile[],
	// The selected tile's id, '' for none: Delete on the keyboard is about it.
	live: '',
	// The tool in hand, '' while browsing.
	tool: '' as '' | 'comment' | 'note',
})

// A route record's name the way the canvas gives it: the frame sends each page's title (Shell's memory router).
export const titleOfRoute = (r: { meta?: { title?: string }; path: string }) => r.meta?.title ?? r.path

// The Demo picks: on show when the frame's Demo shows them; putting them back is the frame's to do.
export const picksShown = (picks: DemoPick[] | undefined) => picksShownIn(page.demo, picks)
export function applyPicks(picks: DemoPick[] | undefined) {
	post('picks:apply', { picks: (picks ?? []).map(({ kind, path, key, option }) => ({ kind, path, key, option })) })
}
