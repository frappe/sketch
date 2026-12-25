// The page's own link keeps where the person is, beside `map=1`: the view, the flow that is picked, the selected tile and
// whether the panel is closed. It is replaced, never pushed, so it adds nothing to the history.
export type Place = { view: 'screens' | 'flows'; pick: string; at: string | null; panel: boolean }

// The page of the prototype the person came from (runtime/shell/DemoPill.vue).
function hashPath() {
	try {
		return decodeURI(location.hash.slice(1))
	} catch {
		return ''
	}
}
export function savedLink() {
	const q = new URLSearchParams(location.search)
	return {
		view: q.get('view') === 'flows' ? ('flows' as const) : ('screens' as const),
		pick: q.get('pick') ?? '',
		at: q.get('at'),
		panel: q.get('panel') !== 'closed',
		path: hashPath(),
	}
}

export function linkTo({ view, pick, at, panel }: Place) {
	const url = new URL(location.href)
	const put = (key: string, value: string | null | false) => (value ? url.searchParams.set(key, value) : url.searchParams.delete(key))
	put('view', view === 'flows' && view)
	put('pick', view === 'flows' && pick)
	put('at', at)
	put('panel', !panel && 'closed')
	url.hash = ''
	return url.href.replace(/#$/, '')
}
