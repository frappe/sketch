// The map page's boot JSON (sketch/viewer.py map_payload): whose prototype it is, and what is known of its map.
import { readBoot } from '../shell/boot'
import { urlTheme } from '../shell/theme'

// What sketch/maps.py says of a map. `stamp` names the recording there is to show, '' when there is none.
export type MapState = { state: 'fresh' | 'stale' | 'missing' | 'failed'; stamp: string; recording: boolean; error: string }

type MapBoot = {
	name: string
	title: string
	slug: string
	owner_username: string
	role: 'owner' | 'editor' | 'viewer' | 'guest' | ''
	// Where the map's files are: `/m/<user>/<slug>/` (sketch/map_file.py).
	base: string
	map: MapState
	prototype_theme: string | null
	csrf_token: string
}

export const boot = readBoot<MapBoot>()
export const signedIn = !!boot.csrf_token
// Who may ask for a new recording, and has an agent to ask.
export const canEdit = boot.role === 'owner' || boot.role === 'editor'

// The prototype's own page, at one of its addresses and in the theme this link has. An address comes from the recording, so it is only ever the hash.
export const prototypeUrl = (path = '') =>
	`/u/${encodeURIComponent(boot.owner_username)}/${encodeURIComponent(boot.slug)}${urlTheme() ? `?theme=${urlTheme()}` : ''}${path.startsWith('/') ? `#${path}` : ''}`
