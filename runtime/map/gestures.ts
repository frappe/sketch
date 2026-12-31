// How a hand moves the canvas: a drag, two fingers, the wheel and a trackpad pinch. A press that did not move is a click,
// and one that is held on a touch screen opens the menu.
import { onBeforeUnmount, onMounted, reactive, ref, type Ref } from 'vue'
import { panBy, zoomAt } from './camera'

// Space held: a drag pans, whatever is under the pointer. `used`: this hold panned, so letting go of Space is no press.
export const hold = reactive({ space: false, used: false })

type Point = { x: number; y: number }
type On = { click: (e: PointerEvent) => void; press: (target: EventTarget | null, x: number, y: number) => void }

export function useGestures(root: Ref<HTMLElement | undefined>, on: On) {
	const panning = ref(false)
	let drag: { last: Point; start: Point; moved: boolean } | null = null
	const fingers = new Map<number, Point>()
	let pinch: (Point & { d: number }) | null = null
	const spread = () => {
		const [a, b] = [...fingers.values()]
		return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) }
	}
	const local = (p: Point) => {
		const r = root.value!.getBoundingClientRect()
		return { x: p.x - r.left, y: p.y - r.top }
	}

	let held: ReturnType<typeof setTimeout> | undefined
	function onDown(e: PointerEvent) {
		clearTimeout(held)
		const wheelButton = e.pointerType === 'mouse' && e.button === 1
		if ((e.button !== 0 && !wheelButton) || (e.target as Element).closest('[data-no-pan]')) return
		const at = { x: e.clientX, y: e.clientY }
		if (e.pointerType === 'touch') {
			fingers.set(e.pointerId, at)
			if (fingers.size === 2) {
				pinch = spread()
				if (drag) drag.moved = true
				return
			}
			if (fingers.size > 2) return
		}
		// Space held, or the middle button: this press is a pan, never a click on a tile.
		const grab = hold.space || wheelButton
		if (grab) {
			e.preventDefault()
			hold.used = true
			panning.value = true
		}
		drag = { last: at, start: at, moved: grab }
		if (e.pointerType === 'touch') held = setTimeout(() => drag && !drag.moved && on.press(e.target, at.x, at.y), 500)
		window.addEventListener('pointermove', onMove)
		window.addEventListener('pointerup', onUp, true)
		window.addEventListener('pointercancel', onCancel, true)
	}
	function onMove(e: PointerEvent) {
		const at = { x: e.clientX, y: e.clientY }
		if (fingers.has(e.pointerId)) fingers.set(e.pointerId, at)
		if (pinch && fingers.size >= 2) {
			const to = spread()
			const from = local(pinch)
			zoomAt(from.x, from.y, to.d / pinch.d)
			panBy(to.x - pinch.x, to.y - pinch.y)
			pinch = to
			return
		}
		if (!drag) return
		if (!drag.moved && Math.hypot(at.x - drag.start.x, at.y - drag.start.y) > 4) {
			drag.moved = panning.value = true
			clearTimeout(held)
		}
		if (drag.moved) panBy(at.x - drag.last.x, at.y - drag.last.y)
		drag.last = at
	}
	function release() {
		window.removeEventListener('pointermove', onMove)
		window.removeEventListener('pointerup', onUp, true)
		window.removeEventListener('pointercancel', onCancel, true)
		clearTimeout(held)
		drag = pinch = null
		fingers.clear()
		panning.value = false
	}
	function onUp(e: PointerEvent) {
		fingers.delete(e.pointerId)
		if (pinch) {
			// One finger is still down: it goes on panning from where it is.
			const [left] = fingers.values()
			if (fingers.size < 2) pinch = null
			if (left && drag) {
				drag.last = left
				return
			}
		}
		const click = drag && !drag.moved
		release()
		if (click) on.click(e)
	}
	// The browser took the gesture over: the drag ends, and nothing is clicked.
	function onCancel(e: PointerEvent) {
		fingers.delete(e.pointerId)
		pinch = null
		if (!fingers.size) release()
	}

	// The wheel moves the canvas both ways at once, and Shift sends a plain one sideways. With Cmd or Ctrl, or as a trackpad
	// pinch, it zooms at the pointer. Safari sends a pinch as gesture events of its own.
	let gesture = 0
	let gestureEnded = 0
	function onWheel(e: WheelEvent) {
		const line = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? innerHeight : 1
		const dx = e.deltaX * line
		const dy = e.deltaY * line
		if (e.ctrlKey || e.metaKey) {
			if (gesture || performance.now() - gestureEnded < 150) return
			const at = local({ x: e.clientX, y: e.clientY })
			zoomAt(at.x, at.y, Math.exp(Math.max(-0.3, Math.min(0.3, -dy * 0.01))))
		} else if (e.shiftKey && !dx) panBy(-dy, 0)
		else panBy(-dx, -dy)
	}
	type GestureEvent = MouseEvent & { scale: number }
	const onGesture = {
		gesturestart: (e: Event) => {
			e.preventDefault()
			gesture = 1
		},
		gesturechange: (e: Event) => {
			e.preventDefault()
			const { scale, clientX, clientY } = e as GestureEvent
			const at = local({ x: clientX, y: clientY })
			zoomAt(at.x, at.y, scale / gesture)
			gesture = scale
		},
		gestureend: (e: Event) => {
			e.preventDefault()
			gesture = 0
			gestureEnded = performance.now()
		},
	}
	onMounted(() => Object.entries(onGesture).forEach(([type, f]) => root.value!.addEventListener(type, f)))
	onBeforeUnmount(release)

	return { panning, onDown, onWheel, release }
}
