// One recording: open the Prototype with `?record=1`, let the Runtime's recorder (runtime/record) walk its screens and
// play its flows, then draw each still it brings back and take its picture in both themes. The map (sketch/maps.py)
// shows the pictures and nothing else: no HTML of a Prototype ever leaves this browser.
//
// The recorder runs in the Prototype's own page, so what it answers is as trustworthy as the Prototype. Everything is
// capped here, and sketch/maps.py checks the shape of it again before it is kept.
import { newRefusals, restrictEgress } from './check-lib.mjs'

// It runs in the background and one at a time, so it may take its time: a large Prototype has 40 screens.
export const RECORD_TIMEOUT_MS = 240000
export const SIZE = { width: 1280, height: 800 }
const THEMES = ['light', 'dark']
const DRAWERS = 3
const MAX_STILLS = 400
const MAX_JSON = 24 * 1024 * 1024
// Two pictures of a page: a small one for the map seen whole, and a large one for a tile looked at closely.
const SMALL = { scale: 0.5, quality: 72 }
// What sketch/maps.py keeps at most, in base64: a picture past it is not worth carrying there.
const MAX_PICTURE = 2_000_000
const MAX_PICTURES = 80_000_000
const largeFor = (count) => ({ scale: count <= 80 ? 2 : count <= 160 ? 1.5 : 1, quality: 75 })

// The page the stills are drawn in: no Prototype, no Runtime. It answers from here, so the site never sees the request,
// and it is on the site's origin so the Runtime's font files are its own.
const EASEL = '/__sketch_still'
// A still is a Prototype's own markup, and nothing in it may run here.
const EASEL_CSP = "script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'"
const EASEL_HTML = '<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden}</style></head><body></body></html>'

export async function runRecord(browser, { url, only = 'all', timeoutMs = RECORD_TIMEOUT_MS, onContext = null } = {}) {
	const start = Date.now()
	const left = () => Math.max(500, start + timeoutMs - Date.now())
	const context = await browser.newContext({ viewport: SIZE, colorScheme: 'light', reducedMotion: 'reduce' })
	onContext?.(context)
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
		const ms = Math.round(only === 'flows' ? left() * 0.8 : left() * 0.7)
		const raw = await within(page.evaluate(([ms, only]) => window.__sketchRecord({ ms, only }).then((r) => JSON.stringify(r)), [ms, only]), ms + 8000)
		if (typeof raw !== 'string' || raw.length > MAX_JSON) throw new Error('the recording is too large')
		const { map, snaps, css, fonts, pictures, box } = JSON.parse(raw)
		const recorded = Date.now()
		await page.close()

		const keys = Object.keys(snaps ?? {}).filter((k) => /^[\w:.-]{1,200}$/.test(k)).slice(0, MAX_STILLS)
		const drawn = only === 'flows' ? { pics: {}, files: {}, unfinished: false } : await draw(context, new URL(EASEL, url).toString(), keys, { snaps, css, fonts, pictures, box }, left, map.theme)
		return {
			status: 'ok',
			errors: [],
			map: { ...map, pics: drawn.pics, unfinished: map.unfinished === true || drawn.unfinished, ms: { ...map.ms, boot: booted - start, pictures: Date.now() - recorded, all: Date.now() - start } },
			files: drawn.files,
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

// The pictures, taken in a few pages at once. `pics` says which picture is a key's, per theme: { key: [light, dark] },
// and `files` holds them, `<n>-s` small and `<n>-l` large. Two keys that look the same (a flow starts on a screen) share
// one. A still that will not draw has no picture, and the map says so on its tile. On a server too busy to take them all
// in time, a still goes without its dark picture before another goes without any; `unfinished` says that happened.
async function draw(context, easel, keys, { snaps, css, fonts, pictures, box }, left, own) {
	const pics = {}
	const files = {}
	const same = new Map()
	for (const key of keys) {
		const look = snaps[key].html + (snaps[key].dark ?? '') + JSON.stringify(snaps[key].scroll)
		same.set(look, [...(same.get(look) ?? []), key])
	}
	const queue = [...same.values()]
	const large = largeFor(queue.length)
	const [count, begun] = [queue.length, Date.now()]
	let next = 0
	let size = 0
	let done = 0
	let unfinished = false
	const late = () => done > 2 && ((Date.now() - begun) / done) * (count - done) > left()
	await context.route(easel, (route) => route.fulfill({ contentType: 'text/html', headers: { 'content-security-policy': EASEL_CSP }, body: EASEL_HTML }))
	await Promise.all(
		Array.from({ length: Math.min(DRAWERS, queue.length) }, async () => {
			const page = await context.newPage()
			const cdp = await context.newCDPSession(page)
			const take = async ({ scale, quality }) =>
				(await cdp.send('Page.captureScreenshot', { format: 'webp', quality, clip: { x: 0, y: 0, ...SIZE, scale } })).data
			await page.goto(easel, { timeout: left() })
			await page.evaluate(setUp, { css, fonts, pictures, box, size: SIZE })
			for (let group = queue.shift(); group && left() > 2500 && size < MAX_PICTURES; group = queue.shift()) {
				try {
					const { html, dark, scroll } = snaps[group[0]]
					await page.evaluate((s) => window.__draw(s), { html, scroll })
					const ids = []
					// A Prototype that sets its own theme looks the same whatever the reader's is.
					for (const theme of own ? [own] : THEMES) {
						if (ids.length && late()) {
							unfinished = true
							break
						}
						if (theme === 'dark' && dark) await page.evaluate((s) => window.__draw(s), { html: dark, scroll })
						await page.evaluate((t) => window.__theme(t), theme)
						const small = await take(SMALL)
						if (ids.length && files[`${ids[0]}-s`] === small) {
							ids.push(ids[0])
							continue
						}
						let big = await take(large)
						if (big.length > MAX_PICTURE) big = await take({ scale: 1, quality: 60 })
						if (big.length > MAX_PICTURE || small.length > MAX_PICTURE) throw new Error('the picture is too large')
						const n = next++
						files[`${n}-s`] = small
						files[`${n}-l`] = big
						size += small.length + big.length
						ids.push(n)
					}
					for (const key of group) pics[key] = [ids[0], ids[1] ?? ids[0]]
				} catch {}
				done++
			}
		}),
	)
	return { pics, files, unfinished: unfinished || (done < count && size < MAX_PICTURES) }
}

// Runs in the easel: a shadow root with a box that stands for the page's <html> and <body>, so the still's rules reach
// the still and nothing else. The box scrolls as the page did, and the frame around it is what a `fixed` header or dialog
// is placed in, so those stay where they were.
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
	const frame = document.createElement('div')
	frame.style.cssText = `position:relative;width:${size.width}px;height:${size.height}px;overflow:hidden;transform:translateZ(0)`
	const box = document.createElement('div')
	box.className = names
	frame.append(box)
	root.append(frame)
	window.__theme = (t) => {
		host.dataset.theme = box.dataset.theme = t
		return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
	}
	window.__draw = async (still) => {
		box.style.cssText = `position:relative;width:${size.width}px;height:${size.height}px;overflow:hidden`
		// Stills are XHTML (runtime/record/capture.ts).
		const tree = new DOMParser().parseFromString(real(still.html), 'application/xhtml+xml').documentElement
		box.replaceChildren(...document.importNode(tree, true).childNodes)
		// The still before may have been scrolled.
		box.scrollTo(0, 0)
		const all = box.querySelectorAll('*')
		for (const [i, top, left] of still.scroll) {
			const e = i < 0 ? box : all[i]
			if (e) (e.scrollTop = top), (e.scrollLeft = left)
		}
		await document.fonts.ready
		await Promise.all([...box.querySelectorAll('img')].map((i) => i.decode().catch(() => {})))
	}
}
