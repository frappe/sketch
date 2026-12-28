// The way from the prototype's own page to its Canvas (runtime/map), which is this address with `map=1`: at the page shown
// here, at one thing of it, or at a comment or a note.
import { urlTheme } from './theme'
import { host } from './host'
import { saveNow } from './notes'

// `pick`: a set (`set:<page>/<set>`), one option of it (`opt:<page>/<set>/<option>`), a page (`page:<path>`), or `auto`, the
// first thing there is on the page. The canvas finds it in its recording (runtime/map/store.ts `placeOf`).
type Target = { pick?: string; comment?: string; note?: string }
const PICK = /^(set:|opt:|page:|auto$)/

export function canvasUrl(path: string, { pick, comment, note }: Target = {}) {
	const query = new URLSearchParams({ map: '1' })
	const theme = urlTheme()
	if (theme) query.set('theme', theme)
	if (comment) query.set('comment', comment)
	if (note) query.set('note', note)
	const at = pick ? `${path}${path.includes('?') ? '&' : '?'}canvas=${encodeURIComponent(pick)}` : path
	return `${location.pathname}?${query}#${at}`
}

// A link from when the canvas was drawn over the page, `#/leads?canvas=set:leads/lead-card`: its address now, else null. A
// prototype may have a `canvas` of its own in its addresses, so only what the canvas wrote counts.
export function oldCanvasLink(hash = location.hash) {
	const [path, query] = hash.slice(1).split('?')
	const q = new URLSearchParams(query)
	const pick = q.get('canvas') ?? ''
	if (!PICK.test(pick)) return null
	q.delete('canvas')
	return canvasUrl(q.size ? `${path}?${q}` : path, { pick })
}

// Notes are saved a moment after they change, and the next page reads what is saved: it waits for them. `name` is there
// once somebody who can write is (Shell.vue).
export async function leaveFor(url: string) {
	if (host.name && (host.role === 'owner' || host.role === 'editor')) await saveNow()
	location.assign(url)
}
