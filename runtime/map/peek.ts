// The enlarged tile, over the map: one page looked at in full without leaving the canvas. It steps through the tiles of the
// view it was opened from: the screens in the panel's order, a flow along the path that is on show, and options and states in
// the order they are on the canvas.
import { computed, ref } from 'vue'
import type { Spot } from '../record/types'
import { layout as canvasLayout, showTile } from './camera'
import { stepName } from './flow'
import { along, waysOn } from './shape'
import { model, pickedFlow, screenPic, selectTile, state, stepPic, tileInfo } from './store'
import type { Rect } from './layout'
import { openPrototype } from './menu'
import { isTurned, onPage, optionAt, pending, stateAt } from './model'
import { picUrl } from './recording'

// `next`: the steps a step of a flow goes on to, more than one at a decision. `at`: where on this page that is pressed;
// a step the flow goes back to has none, for its own place is on another page.
export type NextStep = { key: string; name: string; at?: Spot }
// `part`: the part of the page the tile was about. `live`: the address of the page itself, when that alone shows what is on the
// picture. What is behind a click or in a dialog stays a picture.
export type PeekItem = { key: string; name: string; pic: string; problem: string; next: NextStep[]; part?: Rect; live?: string }

export const peek = ref<string | null>(null)

export const peekItems = computed<PeekItem[]>(() => {
	if (state.view === 'screens')
		return model.value.areas
			.flatMap((a) => a.ids)
			.map((id) => model.value.screens.get(id)!)
			.map((s) => ({ key: s.id, name: s.name, pic: screenPic(s.id), problem: s.problem ?? '', next: [] }))
	// The tiles of Variants and States that have a picture, in the order the canvas has them.
	if (state.view === 'variants' || state.view === 'states')
		return [...(canvasLayout.value?.tiles.keys() ?? [])].flatMap((key) => {
			const info = tileInfo(key)
			const at = state.view === 'variants' ? optionAt(key) : undefined
			const part = at?.option.part ?? at?.set.part
			const live = !isTurned.value && (at?.option ?? stateAt(key)?.tile)?.live
			return info && picUrl(info.pic, 's') ? [{ key, name: info.where, pic: info.pic, problem: '', next: [], part: part ? onPage(part) : undefined, live: live ? info.path : undefined }] : []
		})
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
// Enter or a double click: the page in full, or the prototype itself when there is no picture of it.
export function enlarge(key: string | null) {
	if (!key || peekItems.value.some((i) => i.key === key)) return openPeek(key)
	if (!pending.value && !stateAt(key)?.tile.note && tileInfo(key)?.path) openPrototype(key)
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
	if (state.view !== 'flows') return peekItems.value[peekIndex.value + by]?.key ?? null
	const to = pickedFlow.value && along(pickedFlow.value.shape, Number(peek.value.slice('step-'.length)), by)
	return typeof to === 'number' ? `step-${to}` : null
}
export const peekNext = computed(() => beside(1))
export const peekBefore = computed(() => beside(-1))
export function peekGo(by: 1 | -1) {
	const to = by === 1 ? peekNext.value : peekBefore.value
	if (to) peekTo(to)
}
