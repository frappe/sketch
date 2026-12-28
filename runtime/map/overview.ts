// Where the overview of Variants and of States opens: at what the person was looking at, and at the first thing a search finds.
import { nextTick, onMounted, watch } from 'vue'
import { comeCloser, layout } from './camera'
import { selectTile, state } from './store'

export function useOverview(view: 'variants' | 'states', here: () => string | undefined, bring: (key: string, now?: boolean) => void) {
	const isOverview = () => state.view === view && !!layout.value?.wrap?.overview
	function place() {
		if (!isOverview()) return
		const key = state.selected ?? here()
		if (!key || !layout.value!.tiles.has(key)) return
		if (!state.selected) selectTile(key)
		bring(key, true)
	}
	onMounted(() => nextTick(place))
	watch(() => (view === 'variants' ? state.setId : state.stateScreen), (id) => id || nextTick(place), { flush: 'post' })
	watch(
		() => layout.value?.key,
		() => {
			const first = isOverview() && state.query[view].trim() && layout.value!.tiles.keys().next().value
			if (first && !comeCloser()) bring(first)
		},
		{ flush: 'post' },
	)
}
