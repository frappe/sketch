// One recording: open the Prototype with `?record=1`, let the Runtime's recorder (runtime/record) walk its screens and
// play its flows, then draw each still it brings back and take its picture in both themes. The map (sketch/maps.py)
// shows the pictures and nothing else: no HTML of a Prototype ever leaves this browser.
//
// The recorder runs in the Prototype's own page, so what it answers is as trustworthy as the Prototype. Everything is
// capped here, and sketch/map_recording.py checks the shape of it again before it is kept.
import { newRefusals, restrictEgress } from './check-lib.mjs'

// It runs in the background and one at a time, so it may take its time: a large Prototype has 40 screens.
export const RECORD_TIMEOUT_MS = 240000
// Every option and state is a page of its own to draw, and nobody waits for them: the first part is on show by then.
export const VIEWS_TIMEOUT_MS = 360000
export const SIZE = { width: 1280, height: 800 }
const THEMES = ['light', 'dark']
const DRAWERS = 3
const MAX_STILLS = 400
const MAX_VIEWS = 500
const MAX_JSON = 24 * 1024 * 1024
// The second part comes in lots, all kept until the last pictures are taken. The page says how many there are.
const MAX_LOTS = 100
const MAX_LOTS_JSON = 5 * MAX_JSON
// "busy" and "stopped" are this service's and its caller's own words, and each has the recording asked for again.
const OURS = ['busy', 'stopped']
// Two pictures of a page: a small one for the map seen whole, and a large one for a tile looked at closely.
const SMALL = { scale: 0.5, quality: 72 }
// What sketch/map_recording.py keeps at most, in base64: a picture past it is not worth carrying there.
const MAX_PICTURE = 2_000_000
const MAX_PICTURES = 80_000_000
// The rest of a page that scrolls, for the enlarged tile: this tall at most, in the page's pixels.
const MAX_TALL = 4000
// The elements a picture is known by, for the pins on it.
const MAX_ELEMENTS = 500
// A part of a page, at two pixels to one, with a little of the page around it.
const PART = { scale: 2, quality: 78 }
const AROUND = 24
const largeFor = (count) => ({ scale: count <= 80 ? 2 : count <= 160 ? 1.5 : 1, quality: 75 })

// The page the stills are drawn in: no Prototype, no Runtime. It answers from here, so the site never sees the request,
// and it is on the site's origin so the Runtime's font files are its own.
const EASEL = '/__sketch_still'
// A still is a Prototype's own markup, and nothing in it may run here.
const EASEL_CSP = "script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'"
const EASEL_HTML = '<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden}</style></head><body></body></html>'

// Opens the Prototype with its recorder and hands the page to `use`, in a context that is gone afterwards.
async function withRecorder(browser, { url, timeoutMs, onContext }, use) {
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
		// Text before it is compared: the page can answer with a list that only reads as one of the words.
		const status = String(first.status)
		if (status !== 'ok' || !(await page.evaluate(() => !!window.__sketchRecord)))
			return { status: ['ok', ...OURS].includes(status) ? 'boot-failed' : status, errors: (first.errors ?? []).slice(0, 5) }
		const answer = await use({ context, page, left, easel: new URL(EASEL, url).toString(), ms: { boot: Date.now() - start } })
		answer.map.ms.all = Date.now() - start
		return { status: 'ok', errors: [], ...answer, blocked: refused.origins }
	} finally {
		await context.close().catch(() => {})
	}
}

const readable = (raw) => {
	if (typeof raw !== 'string' || raw.length > MAX_JSON) throw new Error('the recording is too large')
	return JSON.parse(raw)
}
const drawable = (snaps) => Object.keys(snaps ?? {}).filter((k) => /^[\w:.-]{1,400}$/.test(k))

// The first part: the screens and the flows. With `plan` in the answer there is more to draw, and `runViews` takes it.
export async function runRecord(browser, { url, only = 'all', timeoutMs = RECORD_TIMEOUT_MS, onContext = null } = {}) {
	return await withRecorder(browser, { url, timeoutMs, onContext }, async ({ context, page, left, easel, ms: took }) => {
		// Two thirds of the time for the recorder: the pictures come after.
		const ms = Math.round(only === 'flows' ? left() * 0.8 : left() * 0.7)
		const raw = await within(page.evaluate(([ms, only]) => window.__sketchRecord({ ms, only }).then((r) => JSON.stringify(r)), [ms, only]), ms + 8000)
		const { map, snaps, css, fonts, pictures, box, plan } = readable(raw)
		const recorded = Date.now()
		await page.close()

		const drawn = new Drawn()
		if (only !== 'flows') {
			const drawer = new Drawer(context, easel, { snaps, css, fonts, pictures, box }, drawable(snaps).slice(0, MAX_STILLS), left, map.theme, drawn)
			await drawer.run()
		}
		return {
			map: { ...map, pics: drawn.pics, tall: drawn.tall, unfinished: map.unfinished === true || drawn.unfinished, ms: { ...map.ms, ...took, pictures: Date.now() - recorded } },
			files: drawn.files,
			// The pictures of the second part are numbered on from these.
			...(plan ? { plan: { ...plan, next: drawn.next } } : {}),
		}
	})
}

// The second part: every option of every `<Variants>` set and every demo state, from what the first part left (`plan`,
// runtime/record/views.ts). Its answer has only what is new: `sets` and `states` whole, and their pictures.
export async function runViews(browser, { url, plan, timeoutMs = VIEWS_TIMEOUT_MS, onContext = null } = {}) {
	return await withRecorder(browser, { url, timeoutMs, onContext }, async ({ context, page, left, easel, ms: took }) => {
		const drawn = new Drawn(Number(plan.next) || 0)
		const ms = Math.round(left() * 0.7)
		const large = largeFor(plan.sets.flatMap((w) => w.set.options).length + plan.looks.length)
		const drawers = []
		let taking = Promise.resolve()
		let last = { sets: plan.sets.map((w) => w.set), states: plan.looks.map((w) => w.look), unfinished: true }
		const begun = Date.now()
		let size = 0
		try {
			for (let first = true; first || !last.done; first = false) {
				if (drawers.length === MAX_LOTS) throw new Error('the recording has too many parts')
				const options = first ? { plan, ms } : {}
				const raw = await within(page.evaluate((o) => window.__sketchViews(o).then((r) => JSON.stringify(r)), options), Math.max(1000, begun + ms + 15000 - Date.now()))
				const lot = readable(raw)
				if ((size += raw.length) > MAX_LOTS_JSON) throw new Error('the recording is too large')
				last = lot
				const keys = drawable(lot.snaps).slice(0, Math.max(0, MAX_VIEWS - Object.keys(drawn.pics).length))
				const drawer = new Drawer(context, easel, lot, keys, left, plan.theme, drawn, large)
				drawers.push(drawer)
				await taking
				taking = drawer.pictures()
				taking.catch(() => {})
			}
		} catch (e) {
			// What was handed over before is kept.
			last.unfinished = true
			if (!drawers.length) throw e
		}
		const recorded = Date.now()
		await taking
		await page.close().catch(() => {})
		for (const drawer of drawers) await drawer.talls()
		const { sets, states } = last
		// One drawn again somewhere else, and not to be had there after all.
		for (const o of [...sets.flatMap((s) => s.options), ...states]) if (o.why) for (const all of [drawn.pics, drawn.parts, drawn.tall]) delete all[o.pic]
		return {
			map: { sets, states, pics: drawn.pics, parts: drawn.parts, tall: drawn.tall, unfinished: last.unfinished === true || drawn.unfinished, ms: { ...took, views: recorded - begun, pictures: Date.now() - recorded } },
			files: drawn.files,
		}
	})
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
//
// `tall`, once every still has its picture and while there is time: what scrolls in it, to its end. Per key the parts that
// scroll, `at` where they are and `top` how far they were scrolled, with a picture of all of each (`<n>-t`), and `over`,
// what lies over them and stays where it is: a fixed bar, a toast.
//
// `parts` is one more pair for a still that shows a part of the page (`crops`, where on it): that part alone (`<n>-p`).
//
// `<n>-e` is what is on the picture: the elements a person sees, with their boxes, so a comment or a note is on one of them.
//
// All of it goes into `drawn`, which counts the pictures of every lot of one recording.
class Drawn {
	pics = {}
	parts = {}
	tall = {}
	files = {}
	unfinished = false
	size = 0
	#talls = new Map()
	constructor(next = 0) {
		this.next = next
	}
	room = () => this.size < MAX_PICTURES
	add(shots) {
		const n = this.next++
		for (const [kind, data] of Object.entries(shots)) {
			this.files[`${n}-${kind}`] = data
			this.size += data.length
		}
		return n
	}
	addTall(whole) {
		if (!this.#talls.has(whole)) this.#talls.set(whole, this.add({ t: whole }))
		return this.#talls.get(whole)
	}
}

const areSides = (list, count) => Array.isArray(list) && list.length === count && list.every(Number.isFinite)
// The size decides how large the picture gets, and the page says it: past what sketch/map_recording.py `_box` keeps it is none.
const isSize = (list) => areSides(list, 2) && list.every((side) => side > 0 && side <= MAX_TALL)
const around = ([x, y, w, h]) => {
	const [l, t] = [Math.max(0, x - AROUND), Math.max(0, y - AROUND)]
	return { x: l, y: t, width: Math.min(SIZE.width, x + w + AROUND) - l, height: Math.min(SIZE.height, y + h + AROUND) - t }
}

class Drawer {
	constructor(context, easel, { snaps, crops = {}, css, fonts, pictures, box }, keys, left, own, drawn, large) {
		Object.assign(this, { context, easel, snaps, crops, sheet: { css, fonts, pictures, box, size: SIZE }, left, drawn })
		// A Prototype that sets its own theme looks the same whatever the reader's is.
		this.themes = own ? [own] : THEMES
		const same = new Map()
		for (const key of keys) {
			const look = snaps[key].html + (snaps[key].dark ?? '') + JSON.stringify([snaps[key].scroll, crops[key]])
			same.set(look, [...(same.get(look) ?? []), key])
		}
		this.queue = [...same.values()]
		this.again = []
		this.count = this.queue.length
		this.done = 0
		this.large = large ?? largeFor(this.count)
	}

	async run() {
		await this.open(async (easel) => {
			await this.takeAll(easel)
			await this.takeTalls(easel)
		})
		this.close()
	}
	async pictures() {
		await this.open((easel) => this.takeAll(easel))
		this.close()
	}
	async talls() {
		if (this.again.length && this.left() > 6000) await this.open((easel) => this.takeTalls(easel))
	}
	close() {
		if (this.queue.length && this.drawn.room()) this.drawn.unfinished = true
	}

	// A few pages at once, each with the sheet of these stills.
	async open(work) {
		const { context, easel } = this
		await context.route(easel, (route) => route.fulfill({ contentType: 'text/html', headers: { 'content-security-policy': EASEL_CSP }, body: EASEL_HTML }))
		await Promise.all(
			Array.from({ length: Math.min(DRAWERS, this.count) }, async () => {
				const page = await context.newPage()
				const cdp = await context.newCDPSession(page)
				await page.goto(easel, { timeout: this.left() })
				await page.evaluate(setUp, this.sheet)
				await work({
					page,
					take: async ({ scale, quality }, { x, y, width, height } = { x: 0, y: 0, ...SIZE }) =>
						(await cdp.send('Page.captureScreenshot', { format: 'webp', quality, clip: { x, y, width, height, scale } })).data,
					png: async (clip) => (await cdp.send('Page.captureScreenshot', { format: 'png', clip })).data,
				})
				await page.close()
			}),
		)
	}

	async takeAll({ page, take }) {
		const { snaps, crops, drawn, large, left } = this
		const [{ files }, begun] = [drawn, Date.now()]
		const late = () => this.done > 2 && ((Date.now() - begun) / this.done) * (this.count - this.done) > left()
		for (let group = this.queue.shift(); group; group = this.queue.shift()) {
			if (left() < 2500 || !drawn.room()) {
				this.queue.unshift(group)
				break
			}
			try {
				const { html, dark, scroll } = snaps[group[0]]
				const crop = areSides(crops[group[0]]?.at, 4) ? crops[group[0]] : null
				await page.evaluate((s) => window.__draw(s), { html, scroll })
				const on = await page.evaluate((most) => window.__elements(most), MAX_ELEMENTS)
				const [ids, parts] = [[], []]
				for (const theme of this.themes) {
					if (ids.length && late()) {
						drawn.unfinished = true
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
					const part = crop && (await this.takePart(page, take, crop))
					const seen = ids.length ? {} : { e: Buffer.from(JSON.stringify(on)).toString('base64') }
					const n = drawn.add({ s: small, l: big, ...seen, ...(part && part.length <= MAX_PICTURE ? { p: part } : {}) })
					ids.push(n)
					if (files[`${n}-p`]) parts.push(n)
				}
				for (const key of group) {
					drawn.pics[key] = [ids[0], ids[1] ?? ids[0]]
					if (parts.length) drawn.parts[key] = [parts[0], parts[1] ?? parts[0]]
				}
				this.again.push(group)
			} catch {}
			this.done++
		}
	}

	// One option by itself: what is around it is taken away, and it is put at the top left of a picture that is as large for
	// every option of its set. One wider than the window is drawn smaller and taken larger, so it is as sharp.
	async takePart(page, take, { at, size }) {
		if (!isSize(size)) {
			// Moved to the corner: a full Chrome (not the headless shell) now and then repeats the top of a cut from mid-page.
			const { x, y, ...cut } = around(at)
			await page.evaluate((a) => window.__move(a), { x, y })
			const part = await take(PART, { x: 0, y: 0, ...cut })
			await page.evaluate(() => window.__together())
			return part
		}
		const [width, height] = size.map((n) => n + 2 * AROUND)
		const fit = Math.min(1, SIZE.width / width, SIZE.height / height)
		await page.evaluate((a) => window.__alone(a), { at, fit, around: AROUND })
		const part = await take({ ...PART, scale: PART.scale / fit }, { x: 0, y: 0, width: width * fit, height: height * fit })
		await page.evaluate(() => window.__together())
		return part
	}

	async takeTalls({ page, png }) {
		const { snaps, drawn, large, left } = this
		for (let group = this.again.shift(); group && left() > 6000 && drawn.room(); group = this.again.shift()) {
			try {
				const { html, dark, scroll } = snaps[group[0]]
				await page.evaluate((s) => window.__draw(s), { html, scroll })
				const { parts, over } = await page.evaluate((t) => window.__parts(t), MAX_TALL)
				if (!parts.length) continue
				const numbers = parts.map(() => [])
				for (const theme of this.themes) {
					if (theme === 'dark' && dark) {
						await page.evaluate((s) => window.__draw(s), { html: dark, scroll })
						// It scrolls as the light one does, or it goes without.
						if (JSON.stringify((await page.evaluate((t) => window.__parts(t), MAX_TALL)).parts) !== JSON.stringify(parts)) break
					}
					await page.evaluate((t) => window.__theme(t), theme)
					for (const [i, { at, full }] of parts.entries()) {
						const [x, y, width, height] = at
						const shots = []
						for (let top = 0; top < full; top += height) {
							await page.evaluate(([i, top]) => window.__scrollTo(i, top), [i, top])
							// The last one is scrolled to its end, so it overlaps the one before.
							const from = Math.min(top, full - height)
							shots.push([from, await png({ x, y, width, height, scale: large.scale })])
						}
						const whole = await page.evaluate((a) => window.__stitch(a), { shots, w: width * large.scale, h: full * large.scale, scale: large.scale })
						if (!whole || whole.length > MAX_PICTURE) throw new Error('the picture is too large')
						numbers[i].push(drawn.addTall(whole))
					}
				}
				const found = { over, parts: parts.map((p, i) => ({ ...p, pics: [numbers[i][0], numbers[i][1] ?? numbers[i][0]] })) }
				for (const key of group) drawn.tall[key] = found
			} catch {}
		}
	}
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
	// What is taken away for a picture of one option alone (`__alone`).
	const alone = `[data-away],[data-away] *,[data-words],[data-behind]::before,[data-behind]::after{visibility:hidden!important}
[data-behind]{background-color:transparent!important;border-color:transparent!important;outline-color:transparent!important;box-shadow:none!important}
[data-behind=far]{background-image:none!important}`
	// A change of theme is there at once, not half way through a transition.
	sheet.replaceSync(`${real(css)}\n*,*::before,*::after{transition:none!important;animation:none!important}\n${alone}`)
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

	// ---- What a pin can be on
	// Each element a person sees in the page, by its place in the tree, with its box, its tag, its words and its label: what
	// a click on the picture is on, and what finds it again on a later one (runtime/map/elements.ts). What is inside a control
	// is the control, a box that only wraps another is that one, and one as good as the whole page is no element.
	const CONTROL = 'button,a[href],input,select,textarea,summary,[role=button],[role=link],[role=tab],[role=checkbox],[role=radio],[role=switch],[role=menuitem],[role=option]'
	const same = (a, b) => ['left', 'top', 'right', 'bottom'].every((side) => Math.abs(a[side] - b[side]) < 1.5)
	const line = (words) => (words ?? '').replace(/\s+/g, ' ').trim().slice(0, 80)
	// Each edge on the pixel it is painted on.
	const painted = (r) => {
		const [x, y] = [Math.round(r.left), Math.round(r.top)]
		return [x, y, Math.round(r.right) - x, Math.round(r.bottom) - y]
	}
	window.__elements = (most) => {
		const found = []
		const walk = (e, path, clip) => {
			const css = getComputedStyle(e)
			if (css.display === 'none') return
			const r = e.getBoundingClientRect()
			const edge = css.position === 'fixed' ? { left: 0, top: 0, right: size.width, bottom: size.height } : clip
			const at = { left: Math.max(r.left, edge.left), top: Math.max(r.top, edge.top), right: Math.min(r.right, edge.right), bottom: Math.min(r.bottom, edge.bottom) }
			const [w, h] = [at.right - at.left, at.bottom - at.top]
			const control = e.matches(CONTROL)
			const wraps = !control && [...e.children].some((kid) => same(kid.getBoundingClientRect(), r))
			if (w > 3 && h > 3 && w * h < size.width * size.height * 0.7 && !wraps && css.visibility === 'visible') {
				const seen = [[0.5, 0.5], [0.2, 0.2], [0.8, 0.2], [0.2, 0.8], [0.8, 0.8]].some(([x, y]) => {
					const o = root.elementFromPoint(at.left + w * x, at.top + h * y)
					// A disabled control lets the pointer through.
					return o && (e.contains(o) || (control && css.pointerEvents === 'none' && o.contains(e)))
				})
				if (seen) found.push([path.join('.'), ...painted(at), e.tagName.toLowerCase(), line((e.innerText ?? e.textContent) || e.getAttribute('placeholder')), line(e.getAttribute('aria-label'))])
			}
			if (control || e.tagName.toLowerCase() === 'svg') return
			const inner = css.overflowX === 'visible' && css.overflowY === 'visible' ? edge : at
			;[...e.children].forEach((kid, i) => walk(kid, [...path, i], inner))
		}
		;[...box.children].forEach((kid, i) => walk(kid, [i], { left: 0, top: 0, right: size.width, bottom: size.height }))
		// The largest go first when there are too many: a click is on the smallest.
		return found.length <= most ? found : found.sort((a, b) => a[3] * a[4] - b[3] * b[4]).slice(0, most)
	}

	// ---- One option of a set, without what is around it
	const marked = (name) => root.querySelectorAll(`[${name}]`)
	const nextFrame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
	// The colour right behind the set goes under all of the picture. What is behind it without words, a photo, stays.
	window.__alone = ({ at: [x, y, w, h], fit, around }) => {
		const own = [...marked('data-map-own')]
		const holds = (e) => own.some((o) => e.contains(o))
		const covers = (e) => {
			if (e.textContent.trim()) return false
			const r = e.getBoundingClientRect()
			return r.left <= x && r.top <= y && r.right >= x + w && r.bottom >= y + h
		}
		let solid = ''
		for (const o of own)
			for (let kid = o, e = o.parentElement; e && kid !== box; kid = e, e = e.parentElement) {
				if (e.hasAttribute('data-behind')) continue
				for (const t of [...e.childNodes].filter((n) => n.nodeType === 3 && n.data.trim())) {
					const words = document.createElement('span')
					words.dataset.words = ''
					t.replaceWith(words)
					words.append(t)
				}
				const was = solid
				let before = true
				for (const s of e.children) {
					before &&= s !== kid
					if (!holds(s) && !own.some((p) => p.contains(s)) && (solid || !before || !covers(s))) s.dataset.away = ''
				}
				const colour = getComputedStyle(e).backgroundColor
				// A computed colour that lets something through is an rgba() or has a slash.
				if (!solid && !/^rgba|\//.test(colour)) solid = colour
				e.dataset.behind = was && 'far'
			}
		document.body.style.background = solid
		return window.__move({ x: x - around, y: y - around, fit })
	}
	window.__move = ({ x, y, fit = 1 }) => {
		host.style.cssText = `transform-origin:0 0;transform:scale(${fit}) translate(${-x}px,${-y}px)`
		return nextFrame()
	}
	window.__together = () => {
		marked('data-away').forEach((e) => e.removeAttribute('data-away'))
		marked('data-behind').forEach((e) => e.removeAttribute('data-behind'))
		marked('data-words').forEach((e) => e.replaceWith(...e.childNodes))
		document.body.style.background = host.style.cssText = ''
	}

	// ---- What scrolls in the still that is drawn
	const styled = (e, css) => Object.entries(css).forEach(([k, v]) => e.style.setProperty(k, v, 'important'))
	const area = (r) => r.width * r.height
	const rounded = (r) => {
		const [x, y] = [Math.max(0, Math.ceil(r.left)), Math.max(0, Math.ceil(r.top))]
		return [x, y, Math.min(size.width, Math.floor(r.right)) - x, Math.min(size.height, Math.floor(r.bottom)) - y]
	}
	let scrollers = []
	// Up to three parts of the page that scroll, the largest first, never one in another. What lies over one (a hit test
	// tells) stays where it is: it is hidden for the tall picture, and the map draws it over the part. A part mostly covered,
	// by a dialog and its shade, does not scroll for the person either.
	window.__parts = (most) => {
		const seen = (e) => ({ top: e.getBoundingClientRect().top + e.clientTop, bottom: e.getBoundingClientRect().top + e.clientTop + e.clientHeight, left: e.getBoundingClientRect().left + e.clientLeft, right: e.getBoundingClientRect().left + e.clientLeft + e.clientWidth })
		const all = [box, ...box.querySelectorAll('*')].filter((e) => (e === box || /auto|scroll/.test(getComputedStyle(e).overflowY)) && e.tagName !== 'TEXTAREA' && e.scrollHeight - e.clientHeight > 24)
		scrollers = []
		const parts = []
		const over = new Set()
		for (const e of all.sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)) {
			const at = rounded(seen(e))
			const [x, y, w, h] = at
			if (parts.length === 3 || w < 160 || h < 200 || h > e.clientHeight + 1 || h < e.clientHeight - 2) continue
			if (scrollers.some((o) => o.contains(e) || e.contains(o))) continue
			// It lies over one that scrolls, so it is hidden for the tall pictures and drawn as it is.
			if ([...over].some((o) => o.contains(e))) continue
			const [on, tops] = [new Set(), new Map()]
			const stays = (o) => {
				if (tops.has(o)) return tops.get(o)
				const css = getComputedStyle(o)
				const r = o.getBoundingClientRect()
				const stuck = css.position === 'sticky' && ((css.top !== 'auto' && Math.abs(r.top - y - parseFloat(css.top)) < 2) || (css.bottom !== 'auto' && Math.abs(y + h - r.bottom - parseFloat(css.bottom)) < 2))
				tops.set(o, css.position === 'fixed' || stuck)
				return tops.get(o)
			}
			let [hits, free] = [0, 0]
			for (let py = y + 6; py < y + h; py += 20)
				for (let px = x + 6; px < x + w; px += 24) {
					hits++
					let o = root.elementFromPoint(px, py)
					if (!o) continue
					if (e.contains(o)) {
						let fixed = null
						for (; o && o !== e; o = o.parentElement) if (stays(o)) fixed = o
						if (fixed) on.add(fixed)
						else free++
					} else if (o.contains(e)) free++
					else {
						while (o.parentElement && !o.parentElement.contains(e) && area(o.parentElement.getBoundingClientRect()) < (w * h) / 2) o = o.parentElement
						on.add(o)
					}
				}
			if (free < hits * 0.6 || on.size > 12) continue
			scrollers.push(e)
			parts.push({ at, top: Math.round(e.scrollTop), full: Math.max(h, Math.min(most, e.scrollHeight)) })
			on.forEach((o) => over.add(o))
		}
		const lies = [...over].map((o) => rounded(o.getBoundingClientRect())).filter((r) => r[2] > 0 && r[3] > 0)
		over.forEach((o) => styled(o, { visibility: 'hidden' }))
		over.forEach((o) => o.querySelectorAll('*').forEach((k) => styled(k, { visibility: 'hidden' })))
		for (const e of scrollers) {
			styled(e, { 'scrollbar-width': 'none', 'scroll-behavior': 'auto', 'scroll-snap-type': 'none' })
			for (const o of e.querySelectorAll('*')) if (getComputedStyle(o).position === 'sticky') styled(o, { position: 'relative', inset: 'auto' })
		}
		return { parts, over: lies }
	}
	window.__scrollTo = (i, top) => {
		scrollers[i].scrollTop = top
		return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
	}
	window.__stitch = async ({ shots, w, h, scale }) => {
		const sheet = document.createElement('canvas')
		Object.assign(sheet, { width: Math.round(w), height: Math.round(h) })
		const ink = sheet.getContext('2d')
		for (const [top, data] of shots) {
			const img = new Image()
			img.src = `data:image/png;base64,${data}`
			await img.decode()
			ink.drawImage(img, 0, Math.round(top * scale))
		}
		return sheet.toDataURL('image/webp', 0.75).split(',')[1] ?? ''
	}
}
