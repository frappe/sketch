// One check run. Open the Viewer, read what the Runtime already reports, walk
// the routes, screenshot each static one, and take the card images. There is no
// second compiler here: the page is the only source of truth (spec 7.1).

// The walk is capped, and the whole check is capped. A silent cap reads as
// "everything is fine", so every route the walk leaves out goes into `skipped`
// with a reason, and the faults past a page's cap are counted (trap 12).
import { MAX_LOOKS, measureLooks } from './looks.mjs'

/** How long a chart takes to grow before its screenshot: ECharts' default entry animation is 1000 ms. */
export const CHART_SETTLE_MS = 1200
/** The longest a screenshot waits for a chart to appear (its bundle, then its font), and for the images on screen. */
const CHART_ARRIVE_MS = 2500
const IMAGES_MS = 1500
export const MAX_ROUTES = 20
/** Options of `<Variants>` sets drawn in one check, over all its routes. */
export const MAX_OPTIONS = 12
export const CHECK_TIMEOUT_MS = 30000
/** Kept back from the walk, to read the final report, close the page and answer before the cap in checkd.mjs does. */
const REPORT_MS = 2000
export const VIEWPORT = { width: 1280, height: 800 }

// A route with a parameter or a catch-all cannot be visited blind.
const isStatic = (path) => !path.includes(':') && !path.includes('*')
const withOption = (route, link) => `${route}${route.includes('?') ? '&' : '?'}v=${link}`

// The route the Viewer is on, after any redirect.
const landedRoute = (page) => page.evaluate(() => location.hash.slice(1) || '/')

const REASON_PARAM = 'route takes a parameter, so it cannot be visited blind'
const REASON_WILDCARD = 'route is a catch-all pattern, so it cannot be visited blind'
const REASON_CAP = `the route walk is capped at ${MAX_ROUTES} routes`
const REASON_OPTIONS = 'not drawn in this check: pass this route to see it'
const REASON_DEADLINE = 'the check ran out of time before this route'
const REASON_CUT = 'the check ran out of time with this route open: pass it alone to see if it is slow or stuck'

/**
 * Rewrite the URL so the browser sends the site as the HTTP Host header.
 *
 * The caller sends `http://127.0.0.1:8007/...` plus `host: "sketch.localhost"`
 * (Contract 5). Chromium refuses a Host header set through extraHTTPHeaders,
 * so the hostname goes into the URL and a host-resolver rule points it back at
 * the same address. The public hostname is never used: it routes every request
 * out to Cloudflare and back (trap 14).
 *
 * Returns the URL to open and the resolver rule the browser needs.
 */
export function hostRewrite(rawUrl, host) {
	const url = new URL(rawUrl)
	if (!host || host === url.hostname)
		return { url: url.toString(), rule: null, address: url.hostname }

	const address = url.hostname
	url.hostname = host
	return { url: url.toString(), rule: `MAP ${host} ${address}`, address }
}

// The report names the origins it refused, not every URL. One page can ask for
// a hundred pictures from one CDN, and the reader needs the origin once.
export const MAX_BLOCKED_ORIGINS = 20

/** A fresh count of what the filter refused. One per check run. */
export function newRefusals(allowed) {
	return { allowed, origins: [], total: 0 }
}

/** Record one refused request under its origin. */
function refuse(refused, target, kind) {
	refused.total += 1

	let origin = target
	try {
		origin = new URL(target).origin
	} catch {
		// A target this filter cannot parse is still worth naming as it stands.
	}

	const found = refused.origins.find((entry) => entry.origin === origin)
	if (found) {
		found.count += 1
		if (!found.kinds.includes(kind)) found.kinds.push(kind)
		return
	}
	// Past the cap the count still grows, so the summary line stays honest.
	if (refused.origins.length < MAX_BLOCKED_ORIGINS) {
		refused.origins.push({ origin, count: 1, kinds: [kind] })
	}
}

/** The origin a WebSocket URL belongs to, as an HTTP origin. */
function socketOrigin(target) {
	const url = new URL(target)
	url.protocol = url.protocol === 'wss:' ? 'https:' : 'http:'
	return url.origin
}

/**
 * Let a context reach the origin under test and nothing else.
 *
 * A Prototype is JavaScript one user wrote, and the check runs it in a browser
 * on the server. Without this, an `onMounted` fetch reaches a neighbouring
 * bench on loopback or the cloud metadata address, and an iframe of any
 * frameable internal page lands in the screenshot the attacker reads back.
 *
 * An origin match is the whole allowlist. The Viewer document loads its
 * stylesheets, its import map and boot.js from `/assets` on the same origin,
 * and it fetches nothing else. `data:` and `blob:` never leave the browser.
 *
 * A WebSocket needs its own rule. Playwright keeps handshakes off the
 * `context.route` list, so the filter above never sees them and a
 * `new WebSocket('ws://127.0.0.1:8000/')` reaches the neighbouring bench.
 * `context.routeWebSocket` is the list that does see them (Playwright 1.62).
 * The matcher returns false for the origin under test, so an allowed socket is
 * never intercepted and connects as it always did. A matched socket has no
 * `connectToServer` call, so Playwright never opens the server side: the
 * handshake does not leave the browser.
 *
 * Returns the count of what it refused. `egressWarnings` turns it into report
 * lines, because a silent abort renders as an empty picture with no reason.
 *
 * Exported for `sketch/tests/checkd_egress.mjs`, which drives it in a browser.
 */
export async function restrictEgress(context, url, refused = null) {
	const allowed = new URL(url).origin
	const log = refused ?? newRefusals(allowed)

	await context.route('**/*', (route) => {
		const target = route.request().url()
		if (target.startsWith('data:') || target.startsWith('blob:')) return route.continue()
		if (new URL(target).origin === allowed) return route.continue()
		refuse(log, target, route.request().resourceType())
		// The page console reads this as `net::ERR_BLOCKED_BY_CLIENT`.
		return route.abort('blockedbyclient')
	})

	await context.routeWebSocket(
		(target) => socketOrigin(target) !== allowed,
		(socket) => {
			// Under the HTTP origin, so one host is one line in the report.
			refuse(log, socketOrigin(socket.url()), 'websocket')
			// 1008 is "policy violation". The page reads the code and the reason.
			socket.close({ code: 1008, reason: 'the check browser reaches this Prototype only' })
		},
	)

	return log
}

/**
 * What the filter refused, as report warnings.
 *
 * Warnings and not errors. The block is this service's policy, not a defect in
 * the Prototype: a recipe that loads a picture from a CDN is correct code, and
 * `body` below turns a non-empty `errors` list into status `errors`. A silent
 * abort is the real failure here. The picture renders at zero width, and
 * `errors` and `consoleErrors` are both empty, so the agent reads a broken
 * screenshot with no reason for it.
 *
 * `warnings` is the advisory list the report already has, and
 * `mcp/tools.py check_text` prints every entry, so the agent sees this in the
 * text as well as in the structured answer. `file` carries the origin, which
 * is where the block happened.
 */
export function egressWarnings(refused) {
	if (!refused || !refused.total) return []

	const warnings = refused.origins.map((entry) => ({
		kind: 'egress-blocked',
		file: entry.origin,
		message:
			`the check browser refused ${entry.count} request(s) (${entry.kinds.join(', ')}). ` +
			`It runs on the server, so it reaches ${refused.allowed} only. ` +
			'A refused picture or font is empty in the screenshot, and a refused ' +
			'socket never opens. Use upload_asset to embed an image, then import its data URL module.',
	}))

	const named = refused.origins.reduce((sum, entry) => sum + entry.count, 0)
	if (refused.total > named) {
		warnings.push({
			kind: 'egress-blocked',
			file: null,
			message: `${refused.total - named} more request(s) to other origins were refused.`,
		})
	}

	return warnings
}

/**
 * The URL of the same Viewer in another theme.
 *
 * The Viewer reads `theme` from the URL before it reads anything else
 * (spec 12), so one parameter is the whole switch. Every other parameter is
 * kept, including the signature: `theme` sits outside it (spec 7.3).
 */
export function themed(rawUrl, theme) {
	const url = new URL(rawUrl)
	url.searchParams.set('theme', theme)
	return url.toString()
}

/** Validate caller-controlled capture options before allocating a browser context. */
export function validateCheckOptions(options) {
	for (const key of ['screenshot', 'thumbnails', 'fullPage']) {
		if (options[key] !== undefined && typeof options[key] !== 'boolean')
			throw new Error(`${key} must be a boolean`)
	}
	if (options.routes !== undefined && options.routes !== null) {
		if (
			!Array.isArray(options.routes) ||
			!options.routes.length ||
			options.routes.length > MAX_ROUTES
		)
			throw new Error(`routes must contain 1 to ${MAX_ROUTES} concrete paths`)
		for (const path of options.routes) {
			if (
				typeof path !== 'string' ||
				!/^\/(?!\/)[^\\\s]*$/.test(path) ||
				path.length > 2048 ||
				!isStatic(path.split(/[?#]/)[0])
			)
				throw new Error('routes must be concrete paths starting with /, such as /tickets/123')
		}
	}
	if (options.viewport !== undefined) {
		const v = options.viewport
		if (
			!v ||
			!Number.isInteger(v.width) ||
			v.width < 320 ||
			v.width > 2560 ||
			!Number.isInteger(v.height) ||
			v.height < 240 ||
			v.height > 2160
		)
			throw new Error('viewport requires width 320–2560 and height 240–2160')
	}
}

/**
 * Run one check against one browser.
 *
 * `browser` must already carry the host-resolver rule for this URL.
 * Returns the Contract 5 body, always with `skipped` present.
 *
 * `screenshot` returns a light PNG for each visited route. Explicit routes,
 * viewport, and fullPage control the captures. `thumbnails` has a different
 * reader. It takes the landing page only, once per theme, for the gallery card
 * and the feed card. Both are opt-in and neither implies the other.
 */
export async function runCheck(
	browser,
	{
		url,
		screenshot = false,
		thumbnails = false,
		routes: selectedRoutes = null,
		viewport = VIEWPORT,
		fullPage = false,
		timeoutMs = CHECK_TIMEOUT_MS,
		onContext = null,
	} = {},
) {
	validateCheckOptions({ screenshot, thumbnails, routes: selectedRoutes, viewport, fullPage })
	const start = Date.now()
	const deadline = start + timeoutMs
	const walkEnd = deadline - REPORT_MS
	const left = () => Math.max(500, walkEnd - Date.now())

	const context = await browser.newContext({
		viewport,
		// check forces light, so its screenshots stay deterministic (spec 12).
		colorScheme: 'light',
	})
	onContext?.(context)
	const refused = await restrictEgress(context, url)
	const contextReady = Date.now()

	try {
		const page = await context.newPage()
		const initial = new URL(url)
		if (selectedRoutes) initial.hash = selectedRoutes[0]
		await page.goto(initial.toString(), { waitUntil: 'commit', timeout: left() })
		await page.waitForFunction(() => window.__sketch, null, { timeout: left() })
		const reported = Date.now()

		const first = await page.evaluate(() => window.__sketch)
		const routes = first.routes ?? []

		// A tree that does not compile, link or boot never mounts. Nothing to
		// walk, and the report is already final.
		if (['compile-failed', 'link-failed', 'boot-failed', 'empty'].includes(first.status)) {
			return body(first, {
				routes,
				skipped: [],
				visited: [],
				viewport,
				fullPage,
				screenshots: [],
				thumbnails: [],
				refused,
				wall: { start, contextReady, reported, walked: reported, done: Date.now() },
			})
		}

		const visited = []
		const looks = []
		const skipped = []
		const screenshots = []
		const pages = []

		for (const path of selectedRoutes ?? routes) {
			if (!selectedRoutes && !isStatic(path)) {
				skipped.push({ route: path, reason: path.includes(':') ? REASON_PARAM : REASON_WILDCARD })
				continue
			}
			if (pages.length >= MAX_ROUTES) {
				skipped.push({ route: path, reason: REASON_CAP })
				continue
			}
			if (Date.now() >= walkEnd) {
				skipped.push({ route: path, reason: REASON_DEADLINE })
				continue
			}
			const seen = await within(walkEnd, () => look(path))
			if (!seen) {
				skipped.push({ route: path, reason: REASON_CUT })
				continue
			}
			note(seen)
			pages.push({ path, ...seen })
		}

		// The other options of the pages' variants, each drawn once: an option nobody opened is one nobody checked.
		// After every route, so an option never costs a page its visit.
		let drawn = 0
		for (const { path, route, faults, options } of pages) {
			// `known` are the faults of the page itself: an option repeats those it does not change, and is told only its own.
			const known = new Set(faults.map((f) => f.message))
			for (const option of options) {
				const link = withOption(route, option.link)
				const seen = drawn < MAX_OPTIONS && (await within(walkEnd, () => look(path, option)))
				if (!seen) {
					skipped.push({ route: link, reason: REASON_OPTIONS })
					continue
				}
				drawn += 1
				note({ ...seen, route: link, faults: seen.faults.filter((f) => !known.has(f.message)) })
			}
		}

		/** Open one page, as it is or on one of its options, then measure it and photograph it. */
		async function look(path, option = null) {
			// Drive the router directly. Never through the DOM (spec 7.4).
			await page.evaluate((p) => window.__sketchGoto(p), path)
			if (option) await page.evaluate((o) => window.__sketchPick(o, o.value), option)
			const route = await landedRoute(page)
			// A page the rules cannot read is said to be unread, so its silence is not taken for "nothing is wrong".
			const faults = await page.evaluate(measureLooks).catch((e) => [{ kind: 'not-measured', message: `the look of this page could not be measured: ${String(e?.message ?? e).split('\n')[0]}` }])
			// A route that names an option (`?v=`) is asked for as it is.
			const asked = option || thumbnails || /[?&]v=/.test(path)
			const options = asked ? [] : await page.evaluate(() => window.__sketchOptions?.() ?? []).catch(() => [])
			const png = screenshot ? await photograph(page, fullPage, () => left() + REPORT_MS / 2) : null
			if (option) await page.evaluate((o) => window.__sketchPick(o, o.back), option)
			return { route, faults, options, png }
		}

		/** Put a finished look in the report. */
		function note({ route, faults, png }) {
			visited.push(route)
			for (const { kind, message } of faults.slice(0, MAX_LOOKS)) looks.push({ route, kind, message })
			const more = faults.reduce((sum, fault) => sum + (fault.more ?? 0), Math.max(0, faults.length - MAX_LOOKS))
			if (more) looks.push({ route, kind: 'more', message: `${more} more fault(s) on this page, not listed: fix these, then check it again` })
			if (png) screenshots.push({ route, viewport, fullPage, png_base64: png.toString('base64') })
		}
		const walkedAt = Date.now()

		const [final, shots] = await Promise.all([
			// A page still busy when the walk ended does not answer. The report it gave at the start still stands.
			within(deadline - REPORT_MS / 2, () => page.evaluate(() => window.__sketch)),
			// The card images. After the walk, so the walk spends the time budget
			// first, and never on the failed-status path above: a tree that did not
			// mount has no picture to take.
			thumbnails ? takeThumbnails(browser, url, routes, deadline - REPORT_MS / 4, refused) : [],
		])
		return body(final ?? first, {
			routes,
			skipped,
			visited,
			looks,
			viewport,
			fullPage,
			screenshots,
			thumbnails: shots,
			refused,
			wall: { start, contextReady, reported, walked: walkedAt, done: Date.now() },
		})
	} finally {
		await context.close()
	}
}

/** What `work` returns, or null when it is not done by `end`: a look cut short is not reported as one. */
async function within(end, work) {
	const ms = end - Date.now()
	if (ms <= 0) return null

	let timer = null
	const late = new Promise((resolve) => {
		timer = setTimeout(resolve, ms, null)
	})
	return Promise.race([work(), late]).finally(() => clearTimeout(timer))
}

/**
 * One PNG of the page as a person sees it, once its charts and images have arrived.
 *
 * Charts grow in over about a second. A shot taken at once shows empty bars, and agents then chase a bug that is
 * not there. A face or a logo that has not arrived leaves a gray circle. A page with neither waits for nothing.
 */
async function photograph(page, fullPage, left) {
	await page.waitForFunction(chartsArrived, null, { timeout: CHART_ARRIVE_MS }).catch(() => {})
	if (await page.evaluate(() => !!document.querySelector('[_echarts_instance_],canvas'))) await page.waitForTimeout(CHART_SETTLE_MS)
	await page.waitForFunction(imagesArrived, fullPage, { timeout: IMAGES_MS }).catch(() => {})
	// `within` ends a look that takes too long, so the walk's timeout is a little later: at the same moment it would throw,
	// and lose the whole report. Without one, a page whose font never arrives would hold its browser open for ever.
	return page.screenshot({ type: 'png', fullPage, timeout: left() })
}

// These two run inside the page, so they use nothing from this module.

/** No chart is still to come. The bundle loads on demand, and until then a `sketch:ui` chart is a card with no plot. */
function chartsArrived() {
	const seen = (el) => el.clientWidth && el.clientHeight
	const cards = [...document.querySelectorAll('[data-chart]')].filter(seen)
	const plots = [...document.querySelectorAll('[data-slot="chart-plot"]')].filter(seen)
	// ECharts marks the box it draws in. A funnel is an svg and a bar of shares is buttons, with no ECharts behind them.
	return cards.every((el) => el.querySelector('[data-slot="chart-container"]')) && plots.every((el) => el.querySelector('[_echarts_instance_],svg,button'))
}

/** Every image in the picture is there, or failed. A lazy image that is off screen never loads, so it is not waited for. */
function imagesArrived(fullPage) {
	const onScreen = (el) => {
		const box = el.getBoundingClientRect()
		return box.bottom >= 0 && box.right >= 0 && box.top <= innerHeight && box.left <= innerWidth
	}
	return [...document.images].every((el) => el.complete || !el.checkVisibility() || !(onScreen(el) || (fullPage && el.loading !== 'lazy')))
}

/**
 * The route a card shows: `/`, the page the Viewer opens on, when the router
 * names it. A router with no root record opens on nothing, or on its catch-all,
 * so its card falls back to the first static route.
 *
 * `routes` is the router's own list (`router.getRoutes()`), so a `/` that only
 * redirects, or a layout at `/` with a child at `''`, is still named here.
 */
function cardRoute(routes) {
	return routes.includes('/') ? '/' : (routes.find(isStatic) ?? null)
}

/**
 * One PNG per theme of the page a visitor lands on.
 *
 * Each theme is a fresh context and a fresh load, never the page the walk
 * left behind: the walk mounted every page first, and module state or storage
 * one of them wrote would show on the card. A fresh load is a first visit, so
 * Demo states and Variants sit at their defaults, and the Viewer follows a
 * redirect from `/` itself. Dark needs its own context anyway: the Viewer
 * resolves the theme once, at boot (spec 12), and Playwright fixes
 * `colorScheme` when the context is made.
 *
 * A failure here returns fewer images and never throws. The check is the
 * agent's answer about their code; a missing card image is not their bug, and
 * it must not turn a passing check into a failing one.
 */
async function takeThumbnails(browser, url, routes, end, refused) {
	const target = cardRoute(routes)
	if (!target) return []

	const left = () => Math.max(500, end - Date.now())
	const shots = []
	for (const theme of ['light', 'dark']) {
		// One that is late is left out, so the pictures never cost the report.
		const shot = await within(end, () => takeThumbnail(browser, url, theme, target, left, refused))
		if (shot) shots.push(shot)
	}
	return shots
}

/** One theme's card image, or null. The card keeps its last image for that theme. */
async function takeThumbnail(browser, url, theme, target, left, refused) {
	let context = null
	try {
		context = await browser.newContext({ viewport: VIEWPORT, colorScheme: theme })
		// Every context is an egress hole. It loads the same Prototype, so it
		// counts into the same refusals and the report names them once.
		await restrictEgress(context, url, refused)
		const page = await context.newPage()
		// No hash in the URL, so the router starts at `/`, as on a first open.
		await page.goto(themed(url, theme), { waitUntil: 'commit', timeout: left() })
		await page.waitForFunction(() => window.__sketch, null, { timeout: left() })
		if (target !== '/') await page.evaluate((p) => window.__sketchGoto(p), target)
		const route = await landedRoute(page)
		// A fresh load: without the wait, a card shows a chart with no plot.
		const png = await photograph(page, false, left)
		return { theme, route, png_base64: png.toString('base64') }
	} catch {
		return null
	} finally {
		if (context) await context.close().catch(() => {})
	}
}

/**
 * The Contract 5 body.
 *
 * The Runtime fixes its status at mount time. A route reached only during the
 * walk can throw, and that status would still read "ok". Recompute it (trap
 * 13).
 */
function body(
	report,
	{
		routes,
		skipped,
		visited = [],
		looks = [],
		viewport = VIEWPORT,
		fullPage = false,
		screenshots,
		thumbnails = [],
		refused = null,
		wall,
	},
) {
	const errors = (report.errors ?? []).map(error)
	const consoleErrors = report.consoleErrors ?? []
	let status = report.status
	if (status === 'ok' && (errors.length || consoleErrors.length)) status = 'errors'

	return {
		status,
		errors,
		// The egress lines go last, so the Prototype's own warnings read first.
		warnings: [...(report.warnings ?? []).map(warning), ...egressWarnings(refused)],
		consoleErrors,
		routes,
		visited,
		looks,
		viewport,
		fullPage,
		skipped,
		timings: { ...(report.timings ?? {}), ...timings(wall) },
		screenshots,
		thumbnails,
	}
}

// Errors read as `file:line:col message`, so every entry carries the same keys.
function error(entry) {
	const info = entry.info ? ` (${entry.info})` : ''
	return {
		kind: entry.kind ?? 'runtime',
		file: entry.file ?? null,
		line: entry.line ?? null,
		column: entry.column ?? null,
		message: `${entry.message ?? ''}${info}`,
	}
}

function warning(entry) {
	return { kind: entry.kind ?? 'warning', file: entry.file ?? null, message: entry.message ?? '' }
}

function timings(wall) {
	return {
		contextMs: wall.contextReady - wall.start,
		loadMs: wall.reported - wall.contextReady,
		walkMs: wall.walked - wall.reported,
		checkMs: wall.done - wall.start,
	}
}
