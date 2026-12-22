/**
 * What a card cover may be, checked in the browser before the upload starts. The server checks again and re-encodes
 * what it keeps (`sketch/covers.py`), with the same limits.
 */
export const COVER_TYPES = ['image/png', 'image/jpeg', 'image/webp']
export const COVER_MAX_BYTES = 5 * 1024 * 1024

/** Why this file cannot be a cover, in the words the toast shows, or null when it can. */
export function coverFileError(file: { type: string; size: number }): string | null {
  if (!COVER_TYPES.includes(file.type)) return 'Use a PNG, JPG or WebP image.'
  if (file.size > COVER_MAX_BYTES) return `That image is ${megabytes(file.size)} MB. Use one under 5 MB.`
  return null
}

/** One decimal, rounded up, so a file just over the limit never reads as "5.0 MB". */
function megabytes(bytes: number): string {
  return (Math.ceil((bytes / (1024 * 1024)) * 10) / 10).toFixed(1)
}
