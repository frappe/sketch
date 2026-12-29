// Where toasts stand, and for how long one with an Undo does.

// The person looks for the change before reaching for Undo.
export const UNDO_MS = 8000

// Toasts sit above the pill stack and the toolbar in the corner, not over them: the stack's height is
// --sketch-variants-h (DemoPill.vue).
let placed = false
export function placeToasts() {
	if (placed) return
	placed = true
	const style = document.createElement('style')
	style.textContent =
		'[data-sonner-toaster]{--offset-bottom:calc(var(--sketch-variants-h,0px) + 72px)!important;--mobile-offset-bottom:calc(var(--sketch-variants-h,0px) + 72px)!important;}'
	document.head.append(style)
}
