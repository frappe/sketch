// The colours of the canvas and of what floats over it. The canvas is slightly grey in light, so the pages and the bars
// stand out in white, and the darkest surface in dark, where the bars are one step above it.
import { computed } from 'vue'
import { float as surface } from '../shell/floating'
import { shown } from '../shell/theme'

export { surface }
export const dark = computed(() => shown.value === 'dark')
// `--canvas` also covers a line behind a label; `--canvas-2` is a step from it, for an area and for a tile with no picture;
// `--canvas-3` is one more, for a badge.
// The recorder has a copy of `--canvas`, `CANVAS` in runtime/record/cards.ts. Change both, and count RECORDER up (sketch/map_recording.py).
export const canvasColours = computed(() =>
	dark.value ? { '--canvas': 'var(--surface-base)', '--canvas-2': 'var(--surface-gray-1)', '--canvas-3': 'var(--surface-gray-2)' } : { '--canvas': 'var(--surface-gray-1)', '--canvas-2': 'var(--surface-gray-2)', '--canvas-3': 'var(--surface-gray-3)' },
)
// A bar over the canvas.
export const bar = computed(() => `${surface.value} rounded-5 border border-outline-gray-2 shadow-md`)
