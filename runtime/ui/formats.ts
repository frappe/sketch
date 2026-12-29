import dayjs from 'dayjs'

/** An ISO date as people write it: Dec 24, with the year only when it is another one. Any other text is left alone. */
export function day(value: any): string {
  if (!(value instanceof Date) && !/^\d{4}-\d\d-\d\d/.test(value)) return value
  return dayjs(value).format(dayjs(value).year() === dayjs().year() ? 'MMM D' : 'MMM D, YYYY')
}

/** Nothing to show. A 0 is a value. */
export const missing = (value: any) => value === undefined || value === null || value === ''

/** How a figure prints: a name for the usual ones, or your own function. */
export type Format = 'money' | 'percent' | 'number' | ((value: any) => string)
export function printer(format: Format | undefined, short = false, currency = 'USD') {
  if (typeof format === 'function') return format
  const size = short ? { notation: 'compact' as const, maximumFractionDigits: 1 } : { maximumFractionDigits: format === 'money' ? 0 : 1 }
  const to = new Intl.NumberFormat('en-US', format === 'money' ? { style: 'currency', currency, ...size } : size)
  return (v: any) => (typeof v !== 'number' ? String(v) : format === 'percent' ? `${to.format(v)}%` : to.format(v))
}
