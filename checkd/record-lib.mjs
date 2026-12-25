// One recording: open the Prototype with `?record=1`, let the Runtime's recorder (runtime/record) walk its screens and
// play its flows, then draw each still it brings back and take a small picture of it in both themes. The map
// (sketch/maps.py) shows the pictures from afar and the stills up close.
//
// The recorder runs in the Prototype's own page, so what it answers is as trustworthy as the Prototype: sizes are capped
// here, and nothing of it is ever opened outside a sandbox.
import { newRefusals, restrictEgress } from './check-lib.mjs'

export const RECORD_TIMEOUT_MS = 90000
export const SIZE = { width: 1280, height: 800 }
// A picture is half the page's size: sharp on a tile until the still itself takes over.
const SCALE = 0.5
const THEMES = ['light', 'dark']
const DRAWERS = 3
const MAX_STILLS = 400
const MAX_JSON = 24 * 1024 * 1024

// The page the stills are drawn in: no Prototype, no Runtime. It answers from here, so the site never sees the request,
// and it is on the site's origin so the Runtime's font files are its own.
const EASEL = '/__sketch_still'
const EASEL_HTML = '<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden}</style></head><body></body></html>'

export async function runRecord(browser, { url, only = 'all', timeoutMs = RECORD_TIMEOUT_MS } = {}) {
	const start = Date.now()
	const left = () => Math.max(500, start + timeoutMs - Date.now())
	const context = await browser.newContext({ viewport: SIZE, colorScheme: 'light', reducedMotion: 'reduce' })
	const refused = await restrictEgress(context, url, newRefusals(new URL(url).origin))
	try {
		const page = await context.newPage()
		// The recorder never leaves its page: a navigation the Prototype starts would end the recording.
		let opened = false
		await page.route('**/*', (route) =>
			opened && route.request().isNavigationRequest() && route.request().frame() === page.mainFrame() ? route.abort('aborted') : route.fallback(),
		)
		const at = new URL(url)
		at.searchParams.set('record', '1')
		await page.goto(at.toString(), { waitUntil: 'commit', timeout: left() })
		opened = true
		await page.waitForFunction(() => window.__sketch, null, { timeout: left() })
		const first = await page.evaluate(() => window.__sketch)
		if (first.status !== 'ok' || !(await page.evaluate(() => !!window.__sketchRecord)))
			return { status: first.status === 'ok' ? 'boot-failed' : first.status, errors: (first.errors ?? []).slice(0, 5) }
		const booted = Date.now()

		// Two thirds of the time for the recorder: the pictures come after.
		const ms = Math.round(only === 'flows' ? left() * 0.9 : left() * 0.66)
		const raw = await within(page.evaluate(([ms, only]) => window.__sketchRecord({ ms, only }).then((r) => JSON.stringify(r)), [ms, only]), ms + 8000)
		if (typeof raw !== 'string' || raw.length > MAX_JSON) throw new Error('the recording is too large')
		const { map, snaps, css, fonts, pictures, box } = JSON.parse(raw)
		const recorded = Date.now()
		await page.close()

		const keys = Object.keys(snaps ?? {}).filter((k) => /^[\w:.-]{1,200}$/.test(k)).slice(0, MAX_STILLS)
		const pics = only === 'flows' ? {} : await draw(context, new URL(EASEL, url).toString(), keys, { snaps, css, fonts, pictures, box }, left, map.theme)
		return {
			status: 'ok',
			errors: [],
			map: { ...map, ms: { ...map.ms, boot: booted - start, pictures: Date.now() - recorded, all: Date.now() - start } },
			stills: only === 'flows' ? null : { snaps: Object.fromEntries(keys.map((k) => [k, snaps[k]])), css, fonts, pictures, box },
			pics,
			blocked: refused.origins,
		}
	} finally {
		await context.close().catch(() => {})
	}
}

function within(promise, ms) {
	let timer = null
	const cap = new Promise((_, no) => (timer = setTimeout(() => no(new Error('the recording did not finish in time')), ms)))
	return Promise.race([promise, cap]).finally(() => clearTimeout(timer))
}

// Pictures of the screens' stills, a few pages at once. A flow's steps are shown as their stills, so they need none. A still that will not draw has no picture, and the map draws the still.
async function draw(context, easel, keys, { snaps, css, fonts, pictures, box }, left, own) {
	const out = Object.fromEntries(THEMES.map((t) => [t, {}]))
	await context.route(easel, (route) => route.fulfill({ contentType: 'text/html', body: EASEL_HTML }))
	const queue = keys.filter((k) => !k.startsWith('flow:'))
	await Promise.all(
		Array.from({ length: Math.min(DRAWERS, queue.length) }, async () => {
			const page = await context.newPage()
			const cdp = await context.newCDPSession(page)
			await page.goto(easel, { timeout: left() })
			await page.evaluate(setUp, { css, fonts, pictures, box, size: SIZE })
			for (let key = queue.shift(); key && left() > 1500; key = queue.shift()) {
				try {
					await page.evaluate((s) => window.__draw(s), snaps[key])
					for (const theme of THEMES) {
						// A Prototype that sets its own theme looks the same whatever the reader's is.
						await page.evaluate((t) => window.__theme(t), own || theme)
						const { data } = await cdp.send('Page.captureScreenshot', { format: 'webp', quality: 72, clip: { x: 0, y: 0, ...SIZE, scale: SCALE } })
						out[theme][key] = data
					}
				} catch {}
			}
		}),
	)
	return out
}

// Runs in the easel. The same way the map draws a still (runtime/map/still.ts): a shadow root with a box that stands for
// the page's <html> and <body>.
function setUp({ css, fonts, pictures, box: names, size }) {
	const real = (t) => t.replace(/sketch-pic-(\d+)(?!\d)/g, (m, n) => pictures?.[n] ?? m)
	const face = document.createElement('style')
	face.textContent = fonts
	document.head.append(face)
	const host = document.createElement('div')
	document.body.append(host)
	const root = host.attachShadow({ mode: 'open' })
	const sheet = new CSSStyleSheet()
	// A change of theme is there at once, not half way through a transition.
	sheet.replaceSync(`${real(css)}\n*,*::before,*::after{transition:none!important;animation:none!important}`)
	root.adoptedStyleSheets = [sheet]
	const box = document.createElement('div')
	box.className = names
	root.append(box)
	window.__theme = (t) => {
		host.dataset.theme = box.dataset.theme = t
		return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
	}
	window.__draw = async (still) => {
		box.style.cssText = `position:relative;width:${size.width}px;height:${size.height}px;overflow:hidden;transform:translateZ(0)`
		// Stills are XHTML (runtime/record/capture.ts).
		const tree = new DOMParser().parseFromString(real(still.html), 'application/xhtml+xml').documentElement
		box.replaceChildren(...document.importNode(tree, true).childNodes)
		const all = box.querySelectorAll('*')
		for (const [i, top, left] of still.scroll) {
			const e = i < 0 ? box : all[i]
			if (e) (e.scrollTop = top), (e.scrollLeft = left)
		}
		await document.fonts.ready
		await Promise.all([...box.querySelectorAll('img')].map((i) => i.decode().catch(() => {})))
	}
}
