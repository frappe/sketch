// The map page's boot JSON (sketch/viewer.py map_payload): whose prototype it is, and what is known of its map.
import { readBoot, type Person } from '../shell/boot'
import { urlTheme } from '../shell/theme'

// What sketch/maps.py says of a map. `stamp` names the recording there is to show, '' when there is none.
export type MapState = { state: 'fresh' | 'stale' | 'missing' | 'failed'; stamp: string; recording: boolean; error: string }

type MapBoot = {
	name: string
	title: string
	slug: string
	owner_username: string
	// The address that works now, secret and all (runtime/shell/boot.ts).
	address: string
	// The version of its Runtime.
	pin: string
	role: 'owner' | 'editor' | 'viewer' | 'guest' | ''
	// Where the map's files are: `/m/<user>/<slug>/` (sketch/map_file.py).
	base: string
	map: MapState
	prototype_theme: string | null
	csrf_token: string
	// Who is looking, and what the shell needs for their comments and notes, as on the prototype's own page
	// (runtime/shell/boot.ts).
	me: Person | null
	sign_in: boolean
	comments_open: number
	badges: unknown
	annotations: unknown
	annotations_epoch: number
}

export const boot = readBoot<MapBoot>()
export const signedIn = !!boot.csrf_token
// Who may ask for a new recording, and has an agent to ask.
export const canEdit = boot.role === 'owner' || boot.role === 'editor'
// Notes are the owner's, and an invited editor's own; anyone signed in who can open the page may comment (Shell.vue).
export const canNote = boot.role === 'owner' || (boot.role === 'editor' && !!boot.me)
export const canComment = !!boot.me

// The prototype's own page, at one of its addresses and in the theme this link has. An address comes from the
// recording, so it is only ever the hash. `open`: the thread or the tweak to open there.
export function prototypeUrl(path = '', open: { comment?: string; tweak?: string } = {}) {
	const query = new URLSearchParams({ ...(urlTheme() ? { theme: urlTheme()! } : {}), ...open })
	return `/u/${encodeURIComponent(boot.owner_username)}/${encodeURIComponent(boot.slug)}${query.size ? `?${query}` : ''}${path.startsWith('/') ? `#${path}` : ''}`
}
