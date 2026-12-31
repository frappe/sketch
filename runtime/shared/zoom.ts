// Which key asks the canvas for which zoom.
export type ZoomTo = 'in' | 'out' | '1' | 'fit' | 'selection'

// The zoom a key asks for, or null. `mod` is ⌘ or Ctrl.
export function zoomOfKey(e: Pick<KeyboardEvent, 'key' | 'code' | 'shiftKey' | 'altKey' | 'metaKey' | 'ctrlKey'>): ZoomTo | null {
  const plus = e.key === '+' || e.key === '=' || e.code === 'NumpadAdd'
  const minus = e.key === '-' || e.key === '_' || e.code === 'NumpadSubtract'
  if ((e.metaKey || e.ctrlKey) && !e.altKey) return plus ? 'in' : minus ? 'out' : null
  if (e.metaKey || e.ctrlKey || e.altKey) return null
  // The physical Shift+digit keys first: on German and Nordic layouts Shift+0 types '='.
  if (e.shiftKey && e.code === 'Digit1') return 'fit'
  if (e.shiftKey && e.code === 'Digit0') return '1'
  if (e.shiftKey && e.code === 'Digit2') return 'selection'
  if (plus) return 'in'
  if (minus) return 'out'
  return null
}
