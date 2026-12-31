// Where the shell's toasts stand: 12px above the topmost thing Sketch has in the window's bottom right corner (the pill,
// or the annotate bar above it), and flush with its right edge. The Canvas has its own rule (runtime/map/Map.vue).
import { watchEffect } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { INSET } from './corner'
import { chrome } from './view'

// How long one with an Undo stays: the person looks for the change before reaching for it.
export const UNDO_MS = 8000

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
		const tops = [chrome.pill, chrome.bar]
			.filter((b) => !!b && b.top > vh.value / 2 && b.right > vw.value - INSET - TOAST_W && b.left < vw.value - INSET)
			.map((b) => b!.top)
		const bottom = vh.value - Math.min(vh.value, ...tops) + INSET
		style.textContent = `[data-sonner-toaster]{--offset-bottom:${bottom}px!important;--offset-right:${INSET}px!important;--mobile-offset-bottom:${bottom}px!important;--mobile-offset-left:${INSET}px!important;--mobile-offset-right:${INSET}px!important;}`
	})
}
