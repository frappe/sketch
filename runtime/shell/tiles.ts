// The anchor a click on a tile of the Canvas makes.
import type { TileSpot } from '../shared/tiles'
import type { Anchor } from './comments'

// A spot on a tile, as a note or a comment stores it: the page in `route`, the element fields empty, and the click as a
// fraction of the tile. The server checks it again (sketch/comments.py clean_tile_anchor).
export function tileAnchor(spot: TileSpot, at: { fx: number; fy: number }): Anchor {
	return {
		route: spot.route,
		viewport: `${window.innerWidth}x${window.innerHeight}`,
		selector: '',
		component: '',
		componentChain: [],
		file: '',
		element: '',
		text: '',
		offset: { x: at.fx, y: at.fy },
		rect: { x: 0, y: 0, w: 0, h: 0 },
		tile: spot.tile,
	}
}
