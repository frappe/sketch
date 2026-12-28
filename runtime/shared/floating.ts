// The look of every floating bar over a page: the annotate bar, the Demo pill, and the canvas's title and zoom pills.
// One string, so they cannot drift: the canvas-map view controls' border, radius, padding and shadow, on a surface that is
// opaque in both themes (the base surface in light, one step above the page in dark). The theme is the root's data-theme,
// which the shell and the frame both carry.
export const BAR = 'flex items-center gap-1 rounded-5 border border-outline-gray-1 bg-surface-base p-1 shadow-lg [[data-theme=dark]_&]:bg-surface-gray-1'
