/** How a figure prints: a name for the usual ones, or your own function. */
export type Format = 'money' | 'percent' | 'number' | ((value: any) => string)
export function printer(format: Format | undefined, short = false, currency = 'USD') {
  if (typeof format === 'function') return format
  const size = short ? { notation: 'compact' as const, maximumFractionDigits: 1 } : { maximumFractionDigits: format === 'money' ? 0 : 1 }
  const to = new Intl.NumberFormat('en-US', format === 'money' ? { style: 'currency', currency, ...size } : size)
  return (v: any) => (typeof v !== 'number' ? String(v) : format === 'percent' ? `${to.format(v)}%` : to.format(v))
}
