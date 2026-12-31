// On a phone the comment, note and Tweak boxes stand at the bottom of the screen, over the keyboard, instead of beside
// what they are about: beside it they covered it. The page moves up behind the box as far as it has to, so the spot
// the box is about stays in sight above it (view.ts `lift`).
import { computed, onBeforeUnmount, watch, type Ref } from 'vue'
import { useElementSize, useWindowSize } from '@vueuse/core'
import { keyboard } from '../shared/overKeyboard'
import type { Rect } from '../shared/protocol'
import { chrome, narrow } from './view'

// What stays in sight between the spot and the box, and how much of a tall spot does.
const ROOM = 20
const SPOT = 160

// The box's surface at the bottom of the screen: a sheet's, with no scrim, since the page behind it is the subject.
export const DOCK =
	'inset-x-0 rounded-t-[20px] bg-surface-elevation-2 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] shadow-[0_-8px_32px_rgb(0_0_0/0.14)] ring-1 ring-outline-gray-2'

// `spot`: what the box is about, in the page's own coordinates.
export function useDock(el: Ref<HTMLElement | null>, spot: () => Rect | null | undefined) {
	const { height: vh } = useWindowSize()
	const { height } = useElementSize(el, { width: 0, height: 0 }, { box: 'border-box' })
	const lowest = () => {
		const r = spot()
		return r ? r.y + Math.min(r.h, SPOT) : 0
	}

	// The lift is worked out as the box opens or changes height, and not as the page scrolls under it.
	watch(
		[narrow, height, () => keyboard.covers, vh],
		() => {
			if (!narrow.value || !height.value) return void (chrome.dock = null)
			const bottom = vh.value - keyboard.covers
			const top = bottom - height.value
			chrome.dock = { left: 0, right: window.innerWidth, top, bottom: vh.value, lift: Math.round(Math.max(0, Math.min(lowest() + ROOM - top, vh.value - top))) }
		},
		{ immediate: true, flush: 'post' },
	)
	onBeforeUnmount(() => (chrome.dock = null))

	// Over the keyboard it may have all the room there is; at rest it leaves the page the better half.
	return computed(() => ({
		bottom: `${keyboard.covers}px`,
		maxHeight: `${Math.round(keyboard.covers ? keyboard.room * 0.9 : vh.value * 0.55)}px`,
		...(keyboard.covers ? { paddingBottom: '0.75rem' } : {}),
	}))
}
