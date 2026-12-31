// The surface of everything that floats over the page, as in the canvas-map view controls: opaque in both themes,
// the base surface in light and one step above the page in dark.
import { computed } from 'vue'
import { shown } from './theme'
import { BAR } from '../shared/floating'

export const float = computed(() => (shown.value === 'dark' ? 'bg-surface-gray-1' : 'bg-surface-base'))

// The container of a floating toolbar (runtime/shared/floating.ts), dragged by its background.
export const TOOLBAR = `${BAR} cursor-grab touch-none select-none [&_button]:cursor-pointer`
// Its buttons over the live page on a phone: 36px.
export const THUMB = 'max-sm:[&_button]:min-h-9 max-sm:[&_button]:min-w-9 max-sm:[&_button]:items-center max-sm:[&_button]:justify-center'
// The vertical divider between a toolbar's groups: 16px tall, centred, same colour.
export const DIVIDER = 'mx-1 !h-4 !self-center'
