// The pictures a prototype carries as text (data URLs) are in every still that shows them. Each is kept once, and a
// photo far larger than the page is made smaller. A still names it by its number.
import type { Snap } from './types'

const LONG = 1500
const HEAVY = 120_000
const SIDE = 1280
const DATA = /data:(?:image|font|application)\/[\w.+-]+;?[^"'()\s<>]*/g
export const token = (n: number) => `sketch-pic-${n}`

async function smaller(url: string): Promise<string> {
  if (url.length < HEAVY || !/^data:image\/(png|jpe?g|webp|gif|avif)/.test(url)) return url
  const img = new Image()
  img.src = url
  try {
    await img.decode()
  } catch {
    return url
  }
  const by = Math.min(1, SIDE / Math.max(img.naturalWidth, img.naturalHeight))
  const c = document.createElement('canvas')
  c.width = Math.max(1, Math.round(img.naturalWidth * by))
  c.height = Math.max(1, Math.round(img.naturalHeight * by))
  c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height)
  const out = c.toDataURL('image/webp', 0.8)
  return out.length < url.length ? out : url
}

export async function pack(snaps: Record<string, Snap>, css: string): Promise<{ css: string; pictures: string[] }> {
  const at = new Map<string, number>()
  const swap = (text: string) =>
    text.replace(DATA, (url) => {
      if (url.length < LONG) return url
      if (!at.has(url)) at.set(url, at.size)
      return token(at.get(url)!)
    })
  for (const s of Object.values(snaps)) {
    s.html = swap(s.html)
    if (s.dark) s.dark = swap(s.dark)
  }
  const small = swap(css)
  const pictures: string[] = []
  for (const url of at.keys()) pictures.push(await smaller(url.replaceAll('&amp;', '&')))
  return { css: small, pictures }
}
