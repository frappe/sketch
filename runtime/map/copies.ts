// The pages of the recording themselves, drawn where a small picture is not sharp enough: a tile looked at closely, and the
// enlarged page. They come in bundles, each with the sheet its pages share (checkd/copies.mjs).
//
// A copy is a stranger's markup, on a page that acts as the reader. So it is only ever drawn in a frame of its own whose
// sandbox runs no script, sends no form and opens nothing, and whose CSP lets it ask for nothing, of Sketch least of all: the
// frame has our origin, so that would be asked as the reader. It is never put in this document. With our origin its page is
// scrolled from here, and Chrome draws it along with the canvas and not in a process that lags behind a zoom. That must
// never join allow-scripts.
import { boot } from './boot'
import { view } from './camera'
import { PAGE } from './layout'
import type { CopyAt } from './recording'
import { watch } from 'vue'

type Scroll = [number, number, number]
type Still = { html: string; scroll: Scroll[] }
type Bundle = { box: string; fonts: string; styles: string; pictures: string[]; stills: Still[][] }
type Head = { box: string; sheet: number[]; stills: { length: number; scroll: Scroll[] }[][] }

const CSP = `default-src 'none'; base-uri 'none'; form-action 'none'; img-src data:; font-src data: blob:; style-src 'unsafe-inline'`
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
const attr = (text: string) => text.replace(/&/g, '&amp;').replace(/"/g, '&quot;')
// Nothing in a sheet ends it.
const style = (css: string) => `<style>${css.replace(/<\/(?=style)/gi, '<\\/')}</style>`
const filled = (text: string, pictures: string[]) => text.replace(/sketch-pic-(\d+)(?!\d)/g, (was, n) => pictures[n] ?? was)
// The pictures are taken in a shadow root, whose host stands for <html>: what the page inherits, its line height for one, is set there.
const onHtml = (css: string) => css.replace(/(?<![\w\\-]):host(?![\w(-])/g, 'html')
function read(text: string): Bundle {
	let at = text.indexOf('\n') + 1
	const { box, sheet, stills }: Head = JSON.parse(text.slice(0, at))
	const next = (length: number) => text.slice(at, (at += length))
	const [css, fonts, ...pictures] = sheet.map(next)
	return {
		box,
		fonts,
		styles: [filled(onHtml(css), pictures), BASE].map(style).join(''),
		pictures: pictures.map(attr),
		stills: stills.map((themes) => themes.map(({ length, scroll }) => ({ html: next(length), scroll }))),
	}
}
const pageOf = ({ box, fonts, styles, pictures }: Bundle, { html }: Still, theme: string, ours: Fonts) =>
	`<!doctype html><html data-theme="${theme}"><head><meta http-equiv="Content-Security-Policy" content="${CSP}">${style(handed(fonts, ours))}${styles}</head><body><div id="copy" class="${attr(box)}" data-theme="${theme}">${filled(html, pictures)}</div></body></html>`

// ---- The Runtime's own fonts
// Fetched here, as nobody, from the prototype's Runtime and by these names alone, never by an address a page gives. A page
// gets what came back, where its styles name that file. Every page shares them, and they are let go of a while after the last.
const OURS = ['Inter.var.woff2']
const LINGER = 60000
type Fonts = Map<string, string>
let fonts: Promise<Fonts> | null = null
let users = 0
async function fetched(name: string): Promise<[string, string]> {
	const r = await fetch(`/sketch-runtime/${encodeURIComponent(boot.pin)}/${name}`, { credentials: 'omit' })
	if (!r.ok) throw new Error(String(r.status))
	return [name, URL.createObjectURL(await r.blob())]
}
function fontsWhile(gone: AbortSignal): Promise<Fonts> {
	users++
	gone.addEventListener('abort', () => (users--, setTimeout(letGo, LINGER)))
	if (!fonts) {
		const asked = (fonts = Promise.all(OURS.map(fetched)).then((all) => new Map(all)))
		asked.catch(() => (fonts = fonts === asked ? null : fonts))
	}
	return fonts
}
function letGo() {
	if (users) return
	fonts?.then((all) => all.forEach((url) => URL.revokeObjectURL(url))).catch(() => {})
	fonts = null
}
const handed = (css: string, ours: Fonts) => css.replace(/url\("\/sketch-runtime\/[\w.-]+\/([\w.-]+?)(?:\?v=[\d.]+)?"\)/g, (was, name) => (ours.has(name) ? `url("${ours.get(name)}")` : was))

// ---- Drawing one
const PATIENCE = 8000
function loaded(frame: HTMLIFrameElement, html: string, into: HTMLElement, gone: AbortSignal) {
	return new Promise<boolean>((done) => {
		frame.onload = () => done(true)
		// One taken out of the page never loads, and the next in line is not to wait for it.
		gone.addEventListener('abort', () => done(false))
		setTimeout(() => done(false), PATIENCE)
		// No address of its own: Safari holds a blob to this page's `frame-ancestors 'none'`.
		frame.srcdoc = html
		into.append(frame)
	})
}
// Its words are never seen in another font first: with a style worked out, the fonts it needs are on their way.
async function inItsFont(frame: HTMLIFrameElement) {
	const doc = frame.contentDocument!
	void doc.body.offsetWidth
	await Promise.race([doc.fonts.ready, new Promise((done) => setTimeout(done, PATIENCE))])
}
const painted = () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))

// Draws a page into an element, unseen, and shows it once it is painted: until then what is under it stays. Null when it is
// not to be had, or let go of.
export async function drawCopy(at: CopyAt, into: HTMLElement, gone: AbortSignal): Promise<HTMLIFrameElement | null> {
	const [bundle, ours] = await Promise.all([bundleAt(at.url), fontsWhile(gone)])
	const themes = bundle.stills[at.i]
	const still = (at.theme === 'dark' && themes?.[1]) || themes?.[0]
	if (!still || gone.aborted) return null
	const frame = document.createElement('iframe')
	frame.setAttribute('sandbox', 'allow-same-origin')
	frame.setAttribute('referrerpolicy', 'no-referrer')
	frame.setAttribute('aria-hidden', 'true')
	frame.inert = true
	frame.tabIndex = -1
	frame.style.cssText = `position:absolute;left:0;top:0;width:${PAGE.w}px;height:${PAGE.h}px;border:0;pointer-events:none;opacity:0`
	const ok = await loaded(frame, pageOf(bundle, still, at.theme, ours), into, gone)
	if (ok && !gone.aborted) {
		await inItsFont(frame)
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
// The page in it, whose own scroll is the window's.
export const pageIn = (frame: HTMLIFrameElement) => frame.contentDocument!.getElementById('copy')!
function scrollBack(frame: HTMLIFrameElement, scroll: Scroll[]) {
	if (!scroll.length) return
	const box = pageIn(frame)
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
