// The surface of everything that floats over the page, as in the canvas-map view controls: opaque in both themes,
// the base surface in light and one step above the page in dark.
import { computed } from 'vue'
import { shown } from './theme'

export const float = computed(() => (shown.value === 'dark' ? 'bg-surface-gray-1' : 'bg-surface-base'))

// The container of a floating toolbar: the canvas-map view controls' border, radius, padding and shadow.
export const TOOLBAR = 'flex cursor-grab touch-none select-none items-center gap-1 rounded-5 [&_button]:cursor-pointer border border-outline-gray-1 p-1 shadow-lg'
// The vertical divider between a toolbar's groups: 16px tall, centred, same colour.
export const DIVIDER = 'mx-1 !h-4 !self-center'
