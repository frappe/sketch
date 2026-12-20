// Drag an element by its background and snap it to the nearest corner with a short slide, like the annotate toolbar.
import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useElementSize, useWindowSize } from '@vueuse/core'

export type Corner = 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'
export const CORNERS: Corner[] = ['top-left', 'top-right', 'bottom-left', 'bottom-right']
export const INSET = 12
const SLIDE = 200
const EASE = 'cubic-bezier(0.2, 0, 0, 1)'

type Box = { left: number; top: number; w: number; h: number }
// How far in from its corner the element rests, given where it would sit at the corner: it steps aside for what is there.
export type Aside = (corner: Corner, at: Box) => { x: number; y: number }

export function useCorner(el: Ref<HTMLElement | null>, anchor: Ref<Corner>, aside?: Aside, onSnap?: (c: Corner) => void) {
	const { width: vw, height: vh } = useWindowSize()
	const { width: w, height: h } = useElementSize(el, { width: 0, height: 0 }, { box: 'border-box' })
	const ready = computed(() => w.value > 0 && h.value > 0)

	function place(c: Corner, avoid = true) {
		const [v, hz] = c.split('-')
		const at = {
			left: hz === 'left' ? INSET : vw.value - w.value - INSET,
			top: v === 'top' ? INSET : vh.value - h.value - INSET,
			w: w.value,
			h: h.value,
		}
		const a = avoid && aside ? aside(c, at) : { x: 0, y: 0 }
		const left = at.left + (hz === 'left' ? a.x : -a.x)
		const top = at.top + (v === 'top' ? a.y : -a.y)
		return { left: Math.max(0, left), top: Math.max(0, top) }
	}

	const dragPos = ref<{ left: number; top: number } | null>(null)
	const dragging = ref(false)
	const snapping = ref(false)
	let snapTimer = 0
	const rest = computed(() => place(anchor.value))
	const pos = computed(() => dragPos.value ?? rest.value)

	// Anything that moves the resting place slides there, except the first paint.
	watch(
		() => [rest.value.left, rest.value.top],
		() => {
			if (!ready.value || dragging.value) return
			clearTimeout(snapTimer)
			snapping.value = true
			snapTimer = window.setTimeout(() => (snapping.value = false), SLIDE)
		},
	)
	// The grabbing hand is put back whenever the element goes, mid-drag or not.
	onBeforeUnmount(() => {
		clearTimeout(snapTimer)
		document.body.style.cursor = ''
	})

	let grab: { x: number; y: number; left: number; top: number } | null = null
	let swallow = false

	function onPointerdown(e: PointerEvent) {
		if (e.button !== 0) return
		grab = { x: e.clientX, y: e.clientY, ...pos.value }
	}
	function onPointermove(e: PointerEvent) {
		if (!grab) return
		if (!dragging.value) {
			if (Math.hypot(e.clientX - grab.x, e.clientY - grab.y) <= 4) return
			dragging.value = true
			// The grabbing hand holds on the whole page while the drag lasts, so it does not flicker over other things.
			document.body.style.cursor = 'grabbing'
			;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
			clearTimeout(snapTimer)
			snapping.value = false
		}
		dragPos.value = {
			left: Math.min(Math.max(grab.left + e.clientX - grab.x, 0), Math.max(0, vw.value - w.value)),
			top: Math.min(Math.max(grab.top + e.clientY - grab.y, 0), Math.max(0, vh.value - h.value)),
		}
	}
	// pointerup, pointercancel and lostpointercapture all end the drag, so it ends however the pointer goes.
	function onPointerup() {
		const p = dragPos.value
		const was = dragging.value
		grab = null
		dragging.value = false
		document.body.style.cursor = ''
		if (!was || !p) return
		swallow = true
		window.setTimeout(() => (swallow = false), 50)
		let best = anchor.value
		let min = Infinity
		for (const c of CORNERS) {
			const q = place(c, false)
			const d = Math.hypot(q.left - p.left, q.top - p.top)
			if (d < min) {
				min = d
				best = c
			}
		}
		anchor.value = best
		onSnap?.(best)
		snapping.value = true
		dragPos.value = null
		snapTimer = window.setTimeout(() => (snapping.value = false), SLIDE)
	}
	// The click that ends a drag must not press a button.
	function onClickCapture(e: MouseEvent) {
		if (!swallow) return
		swallow = false
		e.stopPropagation()
		e.preventDefault()
	}

	const style = computed(() => ({
		left: `${pos.value.left}px`,
		top: `${pos.value.top}px`,
		visibility: ready.value ? ('visible' as const) : ('hidden' as const),
		transition: snapping.value ? `left ${SLIDE}ms ${EASE}, top ${SLIDE}ms ${EASE}` : 'none',
	}))

	return {
		style,
		dragging,
		pos,
		width: w,
		height: h,
		vw,
		bind: { onPointerdown, onPointermove, onPointerup, onPointercancel: onPointerup, onLostpointercapture: onPointerup, onClickCapture },
	}
}
