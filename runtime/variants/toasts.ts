// Where the page's toasts sit over the canvas: where the Viewer shell puts its own (runtime/shell/toasts.ts), 12px above
// the zoom pill (38px tall, 12px off the edge) and flush with its right edge. While the canvas leaves room for the shell's
// panel (Canvas.vue publishes it in --sketch-panel-w), both stand left of it.
let placed = false
export function placeToasts() {
  if (placed) return
  placed = true
  const style = document.createElement('style')
  style.textContent =
    '[data-sonner-toaster]{--offset-bottom:62px!important;--offset-right:calc(var(--sketch-panel-w,0px) + 12px)!important;--mobile-offset-bottom:62px!important;--mobile-offset-left:12px!important;--mobile-offset-right:12px!important;}'
  document.head.append(style)
}
