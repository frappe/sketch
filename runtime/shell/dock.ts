// On a phone the comment, note and Tweak boxes stand at the bottom of the screen, over the keyboard, instead of beside
// what they are about: beside it they covered it. The page moves up behind the box as far as it has to, so the spot
// the box is about stays in sight above it (view.ts `lift`).
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useElementSize, useEventListener, useWindowSize } from '@vueuse/core'
import { chrome, narrow } from './view'

// Less than this is a browser's bar coming or going, not a keyboard.
const KEYBOARD_FROM = 100
// What stays in sight between the spot and the box.
const ROOM = 20

// The box's surface at the bottom of the screen: a sheet's, with no scrim, since the page behind it is the subject.
export const DOCK =
	'inset-x-0 rounded-t-[20px] bg-surface-elevation-2 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] shadow-[0_-8px_32px_rgb(0_0_0/0.14)] ring-1 ring-outline-gray-2'

// `spot`: the lowest point to keep in sight, in the page's own coordinates.
export function useDock(el: Ref<HTMLElement | null>, spot: () => number) {
	const { height: vh } = useWindowSize()
	const { height } = useElementSize(el, { width: 0, height: 0 }, { box: 'border-box' })
	// A phone's keyboard covers the bottom of the page without making it shorter.
	const keyboard = ref(0)
	const room = ref(vh.value)
	function measure() {
		const v = window.visualViewport
		const covered = v ? Math.round(window.innerHeight - v.height - v.offsetTop) : 0
		// Zoomed in, the numbers say how much of the page is on screen, not where a keyboard is.
		keyboard.value = v && covered > KEYBOARD_FROM && v.scale < 1.05 ? covered : 0
		room.value = keyboard.value ? v!.height : window.innerHeight
	}
	measure()
	useEventListener(window.visualViewport, ['resize', 'scroll'], measure)
	useEventListener(window, 'resize', measure)

	// The lift is worked out as the box opens or changes height, and not as the page scrolls under it.
	watch(
		[narrow, height, keyboard, vh],
		() => {
			if (!narrow.value || !height.value) return void (chrome.dock = null)
			const bottom = vh.value - keyboard.value
			const top = bottom - height.value
			chrome.dock = { left: 0, right: window.innerWidth, top, bottom: vh.value, lift: Math.round(Math.max(0, Math.min(spot() + ROOM - top, vh.value - top))) }
		},
		{ immediate: true, flush: 'post' },
	)
	onBeforeUnmount(() => (chrome.dock = null))

	// Over the keyboard it may have all the room there is; at rest it leaves the page the better half.
	const style = computed(() => ({
		bottom: `${keyboard.value}px`,
		maxHeight: `${Math.round(keyboard.value ? room.value * 0.9 : vh.value * 0.55)}px`,
		...(keyboard.value ? { paddingBottom: '0.75rem' } : {}),
	}))
	return { docked: narrow, style }
}
