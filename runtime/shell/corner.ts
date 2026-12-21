// Drag an element by its background and snap it to the nearest anchor with a short slide: the annotate bar (six
// anchors, Toolbar.vue) and the pill (four corners, DemoPill.vue).
import { computed, onBeforeUnmount, ref, type Ref } from 'vue'
import { useElementSize, useWindowSize } from '@vueuse/core'
import { clamp } from '../shared/dom'

export type Corner = 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'
export const CORNERS: Corner[] = ['top-left', 'top-right', 'bottom-left', 'bottom-right']
export const INSET = 12
const SLIDE = 200
const EASE = 'cubic-bezier(0.2, 0, 0, 1)'

type Pos = { left: number; top: number }
// Where the anchor is kept: read once on setup, written on each snap.
export type AnchorStore<A extends string> = { read: () => A; write: (a: A) => void }
// Where the element rests at an anchor. `avoid` is false when a drag measures against it: it snaps to the bare anchor.
export type Place<A extends string> = (a: A, avoid: boolean) => Pos

export function useCorner<A extends string>(el: Ref<HTMLElement | null>, anchors: readonly A[], store: AnchorStore<A>, place: Place<A>) {
	const { width: vw, height: vh } = useWindowSize()
	const { width: w, height: h } = useElementSize(el, { width: 0, height: 0 }, { box: 'border-box' })
	const ready = computed(() => w.value > 0 && h.value > 0)
	const anchor = ref(store.read()) as Ref<A>
	const rest = computed(() => place(anchor.value, true))
	const dragPos = ref<Pos | null>(null)
	const pos = computed(() => dragPos.value ?? rest.value)
	const dragging = ref(false)
	const snapping = ref(false)
	let snapTimer = 0

	function slide() {
		clearTimeout(snapTimer)
		snapping.value = true
		snapTimer = window.setTimeout(() => (snapping.value = false), SLIDE)
	}
	// The grabbing hand is put back whenever the element goes, mid-drag or not.
	onBeforeUnmount(() => {
		clearTimeout(snapTimer)
		document.body.style.cursor = ''
	})

	// A press anywhere on the element may become a drag: past 4px of travel it is one, and the click that ends it is
	// swallowed so no button fires.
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
			left: clamp(grab.left + e.clientX - grab.x, 0, vw.value - w.value),
			top: clamp(grab.top + e.clientY - grab.y, 0, vh.value - h.value),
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
		anchor.value = nearest(p)
		store.write(anchor.value)
		dragPos.value = null
		slide()
	}
	// The click that ends a drag must not press a button.
	function onClickCapture(e: MouseEvent) {
		if (!swallow) return
		swallow = false
		e.stopPropagation()
		e.preventDefault()
	}
	function nearest(p: Pos) {
		let best = anchor.value
		let min = Infinity
		for (const a of anchors) {
			const q = place(a, false)
			const d = Math.hypot(q.left - p.left, q.top - p.top)
			if (d < min) {
				min = d
				best = a
			}
		}
		return best
	}

	const style = computed(() => ({
		left: `${pos.value.left}px`,
		top: `${pos.value.top}px`,
		visibility: ready.value ? ('visible' as const) : ('hidden' as const),
		transition: snapping.value ? `left ${SLIDE}ms ${EASE}, top ${SLIDE}ms ${EASE}` : 'none',
	}))

	return {
		anchor,
		style,
		dragging,
		snapping,
		ready,
		rest,
		slide,
		pos,
		width: w,
		height: h,
		vw,
		vh,
		bind: { onPointerdown, onPointermove, onPointerup, onPointercancel: onPointerup, onLostpointercapture: onPointerup, onClickCapture },
	}
}

// An anchor kept in this browser under `key`; without storage it lasts the visit.
export function localAnchor<A extends string>(key: string, anchors: readonly A[], fallback: A): AnchorStore<A> {
	return {
		read() {
			try {
				const v = localStorage.getItem(key)
				if ((anchors as readonly unknown[]).includes(v)) return v as A
			} catch {
				// No storage: the fallback until it is moved.
			}
			return fallback
		},
		write(a) {
			try {
				localStorage.setItem(key, a)
			} catch {
				// Kept for this visit only.
			}
		},
	}
}
