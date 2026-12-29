// The pages of the recording themselves, drawn where a small picture is not sharp enough: a tile looked at closely, and the
// enlarged page. They come in bundles, each with the sheet its pages share (checkd/copies.mjs).
//
// A copy is a stranger's markup, on a page that acts as the reader. So it is only ever drawn in a frame of its own whose
// sandbox runs no script, sends no form and opens nothing, and whose CSP lets nothing in but Sketch's own fonts. It is never
// put in this document. `reach` gives the frame our origin, to scroll its page from here; that must never join allow-scripts.
import { view } from './camera'
import { PAGE } from './layout'
import type { CopyAt } from './recording'
import { watch } from 'vue'

type Scroll = [number, number, number]
type Still = { html: string; scroll: Scroll[] }
type Bundle = { box: string; head: string; pictures: string[]; stills: Still[][] }
type Head = { box: string; sheet: number[]; stills: { length: number; scroll: Scroll[] }[][] }

const FONTS = `${location.origin}/sketch-runtime/`
const CSP = `default-src 'none'; base-uri 'none'; form-action 'none'; img-src data:; font-src data: ${FONTS}; style-src 'unsafe-inline'`
// The page is as it was for the picture: no scrollbars, nothing under way, and an edge that nothing scrolls past.
const BASE = `html,body{margin:0;overflow:hidden;background:#fff}
#copy{position:relative;width:${PAGE.w}px;height:${PAGE.h}px;overflow:hidden}
*,*::before,*::after{transition:none!important;animation:none!important;scrollbar-width:none!important;scroll-behavior:auto!important;scroll-snap-type:none!important}`

// ---- The bundles
// Text of a few MB each, so only the last ones are held; the browser's cache has the others.
const HELD = 4
const bundles = new Map<string, Promise<Bundle>>()
function bundleAt(url: string): Promise<Bundle> {
	const held = bundles.get(url) ?? fetch(url, { credentials: 'same-origin' }).then(async (r) => (r.ok ? read(await r.text()) : Promise.reject(new Error(String(r.status)))))
	bundles.delete(url)
	bundles.set(url, held)
	held.catch(() => bundles.delete(url))
	if (bundles.size > HELD) bundles.delete(bundles.keys().next().value!)
	return held
}
const xml = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;')
const attr = (text: string) => xml(text).replace(/"/g, '&quot;')
const filled = (text: string, pictures: string[]) => text.replace(/sketch-pic-(\d+)(?!\d)/g, (was, n) => pictures[n] ?? was)
// The photos are taken in a shadow root, whose host stands for <html>: what the page inherits, its line height for one, is set there.
const onHtml = (css: string) => css.replace(/(?<![\w\\-]):host(?![\w(-])/g, 'html')
function read(text: string): Bundle {
	let at = text.indexOf('\n') + 1
	const { box, sheet, stills }: Head = JSON.parse(text.slice(0, at))
	const next = (length: number) => text.slice(at, (at += length))
	const [css, fonts, ...pictures] = sheet.map(next)
	// A blob has no address for Sketch's own fonts to be relative to.
	const ours = fonts.replace(/url\((["']?)\/(?!\/)/g, `url($1${location.origin}/`)
	const styles = [ours, filled(onHtml(css), pictures), BASE].map((s) => `<style>${xml(s)}</style>`).join('')
	// The frame has loaded only when these have, so its words are never seen in another font first.
	const waited = [...new Set([...ours.matchAll(/url\(["']?([^"')]+)/g)].map(([, url]) => url))].filter((url) => url.startsWith(FONTS))
	const early = waited.slice(0, 4).map((url) => `<link rel="preload" as="font" crossorigin="" href="${attr(url)}"/>`).join('')
	return {
		box,
		head: `<head><meta http-equiv="Content-Security-Policy" content="${CSP}"/>${early}${styles}</head>`,
		pictures: pictures.map(xml),
		stills: stills.map((themes) => themes.map(({ length, scroll }) => ({ html: next(length), scroll }))),
	}
}
// XHTML, as it was recorded (runtime/record/capture.ts).
const pageOf = ({ box, head, pictures }: Bundle, { html }: Still, theme: string) =>
	`<html xmlns="http://www.w3.org/1999/xhtml" data-theme="${theme}">${head}<body><div id="copy" class="${attr(box)}" data-theme="${theme}">${filled(html, pictures)}</div></body></html>`

// ---- Drawing one
const PATIENCE = 8000
function loaded(frame: HTMLIFrameElement, html: string, into: HTMLElement, gone: AbortSignal) {
	const url = URL.createObjectURL(new Blob([html], { type: 'application/xhtml+xml' }))
	return new Promise<boolean>((done) => {
		frame.onload = () => done(true)
		// One taken out of the page never loads, and the next in line is not to wait for it.
		gone.addEventListener('abort', () => done(false))
		setTimeout(() => done(false), PATIENCE)
		frame.src = url
		into.append(frame)
	}).finally(() => URL.revokeObjectURL(url))
}
const painted = () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))

// Draws a page into an element, unseen, and shows it once it is painted: until then what is under it stays. Null when it is
// not to be had, or let go of.
export async function drawCopy(at: CopyAt, into: HTMLElement, reach: boolean, gone: AbortSignal): Promise<HTMLIFrameElement | null> {
	const bundle = await bundleAt(at.url)
	const themes = bundle.stills[at.i]
	const still = (at.theme === 'dark' && themes?.[1]) || themes?.[0]
	if (!still || gone.aborted) return null
	const frame = document.createElement('iframe')
	// Without `reach` or a place to scroll to, it has an origin of its own: Chrome then draws it in another process, and the canvas never waits for it.
	frame.setAttribute('sandbox', reach || still.scroll.length ? 'allow-same-origin' : '')
	frame.setAttribute('referrerpolicy', 'no-referrer')
	frame.setAttribute('aria-hidden', 'true')
	frame.inert = true
	frame.tabIndex = -1
	frame.style.cssText = `position:absolute;left:0;top:0;width:${PAGE.w}px;height:${PAGE.h}px;border:0;pointer-events:none;opacity:0`
	const ok = await loaded(frame, pageOf(bundle, still, at.theme), into, gone)
	if (ok && !gone.aborted) {
		scrollBack(frame, still.scroll)
		await painted()
	}
	if (ok && !gone.aborted) {
		frame.style.opacity = ''
		return frame
	}
	frame.remove()
	return null
}
function scrollBack(frame: HTMLIFrameElement, scroll: Scroll[]) {
	const box = scroll.length ? frame.contentDocument?.getElementById('copy') : null
	if (!box) return
	const all = box.querySelectorAll('*')
	for (const [i, top, left] of scroll) (i < 0 ? box : all[i])?.scrollTo(left, top)
}

// ---- Whose turn it is
// The copies of tiles are drawn a few at a time, and none is begun while the canvas moves.
const lines = Array.from({ length: 3 }, () => Promise.resolve<unknown>(null))
let next = 0
const atRest = () =>
	new Promise<void>((done) => {
		if (!view.moving) return done()
		const stop = watch(
			() => view.moving,
			(moving) => moving || (stop(), done()),
		)
	})
export function inTurn<T>(draw: () => Promise<T>): Promise<T> {
	const at = next++ % lines.length
	const turn = lines[at].then(atRest).then(draw)
	lines[at] = turn.catch(() => {})
	return turn
}
