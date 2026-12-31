// Where the shell's toasts stand: 12px above the topmost thing Sketch has in the window's bottom right corner (the pill,
// or the annotate bar above it; on the canvas the zoom pill), and flush with its right edge. runtime/variants/toasts.ts
// is the same for the toasts of the frame's canvas.
import { watchEffect } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { PANEL_W, canvas } from './canvas'
import { INSET } from './corner'
import { chrome } from './view'

// A toast's width (frappe-ui ToastProvider). A phone's is as wide as the window.
const TOAST_W = 360

let placed = false
export function placeToasts() {
	if (placed) return
	placed = true
	const style = document.createElement('style')
	document.head.append(style)
	const { width: vw, height: vh } = useWindowSize()
	watchEffect(() => {
		// The canvas's panel is 12px off the edge, and what is left of it starts 12px from it.
		const right = canvas.open && canvas.reserve ? PANEL_W : INSET
		const zoom = canvas.open ? canvas.pills.map((p) => ({ left: p.x, top: p.y, right: p.x + p.w })) : []
		const tops = [chrome.pill, chrome.bar, chrome.dock, ...zoom]
			.filter((b) => !!b && b.top > vh.value / 2 && b.right > vw.value - right - TOAST_W && b.left < vw.value - right)
			.map((b) => b!.top)
		const bottom = vh.value - Math.min(vh.value, ...tops) + INSET
		style.textContent = `[data-sonner-toaster]{--offset-bottom:${bottom}px!important;--offset-right:${right}px!important;--mobile-offset-bottom:${bottom}px!important;--mobile-offset-left:${INSET}px!important;--mobile-offset-right:${INSET}px!important;}`
	})
}
