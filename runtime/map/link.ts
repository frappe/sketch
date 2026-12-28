// The page's own link keeps where the person is, beside `map=1`: the view, what is picked in it (a flow, a set of variants, or
// the screen whose states are open), the selected tile and whether the panel is closed. It is replaced, never pushed, so it
// adds nothing to the history.
export const VIEWS = ['screens', 'flows', 'variants', 'states'] as const
export type View = (typeof VIEWS)[number]
export type Place = { view: View; pick: string; at: string | null; panel: boolean }

// The page of the prototype the person came from (runtime/shell/DemoPill.vue).
function hashPath() {
	try {
		return decodeURI(location.hash.slice(1))
	} catch {
		return ''
	}
}
// What a link of the first canvas had in the hash, `#/leads?canvas=set:leads/lead-card`: read once the recording is there
// (store.ts `arrivedAt`).
function oldPick(hash: string) {
	const [path, query] = hash.split('?')
	const q = new URLSearchParams(query)
	const canvas = q.get('canvas') ?? ''
	q.delete('canvas')
	return { path: q.size ? `${path}?${q}` : path, canvas }
}
export function savedLink() {
	const q = new URLSearchParams(location.search)
	return {
		view: VIEWS.find((v) => v === q.get('view')) ?? 'screens',
		pick: q.get('pick') ?? '',
		at: q.get('at'),
		panel: q.get('panel') !== 'closed',
		comment: q.get('comment') ?? '',
		note: q.get('note') ?? '',
		...oldPick(hashPath()),
	}
}

export function linkTo({ view, pick, at, panel }: Place) {
	const url = new URL(location.href)
	const put = (key: string, value: string | null | false) => (value ? url.searchParams.set(key, value) : url.searchParams.delete(key))
	put('view', view !== 'screens' && view)
	put('pick', view !== 'screens' && pick)
	put('at', at)
	put('panel', !panel && 'closed')
	put('comment', null)
	put('note', null)
	url.hash = ''
	return url.href.replace(/#$/, '')
}
