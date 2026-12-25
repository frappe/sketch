// The enlarged tile, over the map: one page looked at in full without leaving the canvas. It steps through the tiles of the
// view it was opened from: the screens in the panel's order, and a flow along the path that is on show.
import { computed, ref } from 'vue'
import type { Spot } from '../record/types'
import { stepName } from './flow'
import { along, waysOn } from './shape'
import { model, pickedFlow, screenPic, selectTile, state, stepPic } from './store'
import { showTile } from './camera'

// `next`: the steps a step of a flow goes on to, more than one at a decision. `at`: where on this page that is pressed;
// a step the flow goes back to has none, for its own place is on another page.
export type NextStep = { key: string; name: string; at?: Spot }
export type PeekItem = { key: string; name: string; pic: string; problem: string; next: NextStep[] }

export const peek = ref<string | null>(null)

export const peekItems = computed<PeekItem[]>(() => {
	if (state.view === 'screens')
		return model.value.areas
			.flatMap((a) => a.ids)
			.map((id) => model.value.screens.get(id)!)
			.map((s) => ({ key: s.id, name: s.name, pic: screenPic(s.id), problem: s.problem ?? '', next: [] }))
	const flow = pickedFlow.value
	if (!flow) return []
	const { shape, steps } = flow
	return shape.order.map((i) => ({
		key: `step-${i}`,
		name: stepName(shape, steps, i),
		pic: stepPic(flow.id, i),
		problem: steps[i].problem ?? '',
		next: waysOn(shape, i).map((way) => ({ key: `step-${way.step}`, name: stepName(shape, steps, way.step), at: way.back ? undefined : steps[way.step].at })),
	}))
})
export const peekIndex = computed(() => peekItems.value.findIndex((i) => i.key === peek.value))
export const peekItem = computed(() => peekItems.value[peekIndex.value] ?? null)

export function openPeek(key: string | null) {
	if (peek.value || !peekItems.value.some((i) => i.key === key)) return
	selectTile(key)
	peek.value = key
}
// The canvas goes along when the tile it will shrink back into is out of sight.
export function peekTo(key: string) {
	peek.value = key
	selectTile(key)
	showTile(key)
}
// The tile after or before this one; none past either end.
const beside = (by: 1 | -1) => {
	if (!peek.value) return null
	if (state.view === 'screens') return peekItems.value[peekIndex.value + by]?.key ?? null
	const to = pickedFlow.value && along(pickedFlow.value.shape, Number(peek.value.slice('step-'.length)), by)
	return typeof to === 'number' ? `step-${to}` : null
}
export const peekNext = computed(() => beside(1))
export const peekBefore = computed(() => beside(-1))
export function peekGo(by: 1 | -1) {
	const to = by === 1 ? peekNext.value : peekBefore.value
	if (to) peekTo(to)
}
