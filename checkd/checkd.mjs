// sketch-checkd. A daemon on 127.0.0.1:8010 that serves POST /check, and POST /record for the map of a Prototype.
//
// A daemon, not one process per check: the 350 ms gap is Node boot and the
// Playwright import, not the browser. Chromium launches in 45 ms (spec 7.3).
// One browser, one fresh context per check. Concurrency is capped and the rest
// queues, because eight at once degrades every one of them.
import { createServer } from 'node:http'
import { chromium } from 'playwright'
import { CHECK_TIMEOUT_MS, hostRewrite, runCheck, validateCheckOptions } from './check-lib.mjs'
import { launcher } from './launch.mjs'
import { RECORD_TIMEOUT_MS, runRecord, runViews, VIEWS_TIMEOUT_MS } from './record-lib.mjs'

const PORT = Number(process.env.SKETCH_CHECKD_PORT || 8010)
const HOST = process.env.SKETCH_CHECKD_HOST || '127.0.0.1'
const CONCURRENCY = Number(process.env.SKETCH_CHECKD_CONCURRENCY || 4)
const TIMEOUT_MS = Number(process.env.SKETCH_CHECKD_TIMEOUT_MS || CHECK_TIMEOUT_MS)
const RECORD_MS = Number(process.env.SKETCH_CHECKD_RECORD_TIMEOUT_MS || RECORD_TIMEOUT_MS)
const VIEWS_MS = Number(process.env.SKETCH_CHECKD_VIEWS_TIMEOUT_MS || VIEWS_TIMEOUT_MS)
const MAX_BODY = 64 * 1024
// The second part of a recording is asked for with what the first one left (`plan`).
const MAX_PLAN = 4 * 1024 * 1024

// ------------------------------------------------------------ the browsers
// One browser per host rewrite rule. A resolver rule is a launch argument, so
// a second site would need a second browser. In practice there is one.
const browsers = new Map()
const launch = launcher(chromium)

async function getBrowser(rule) {
	const key = rule ?? 'none'
	const found = browsers.get(key)
	if (found && found.isConnected()) return found

	const browser = await launch(rule ? [`--host-resolver-rules=${rule}`] : [])
	browsers.set(key, browser)
	return browser
}

// ------------------------------------------------------------- the queue
// Past the cap, a check waits. It does not slow the checks already running.
//
// The wait line itself is capped. One account can fire many checks at once, and
// an unbounded array holds a promise per call for as long as the process lives,
// even after every caller has timed out and gone.
function lane(size, maxWaiting) {
	let running = 0
	const waiting = []
	return {
		acquire() {
			if (running < size) {
				running += 1
				return Promise.resolve()
			}
			// The server catch turns this into bootFailed(), checkd's normal answer
			// for its own failure.
			if (waiting.length >= maxWaiting) return Promise.reject(new Error('the check service is busy'))
			return new Promise((resolve) => waiting.push(resolve))
		},
		release() {
			const next = waiting.shift()
			if (next) return next()
			running -= 1
		},
	}
}
const checks = lane(CONCURRENCY, 32)
// A recording takes minutes where a check takes seconds, so it has a lane of its own: one at a time, and no agent ever
// waits for one. Its callers are background jobs, which come back later when the line is full. One may wait: each holds
// a worker of the site while it does.
const records = lane(1, 1)
// Its second part, the options and states, never keeps a first part waiting.
const views = lane(1, 0)

// ------------------------------------------------------------- the answer
// checkd's own failure is still an answer. The agent gets HTTP 200 and one
// readable error, never a dead socket.
function bootFailed(message) {
	return {
		status: 'boot-failed',
		errors: [{ kind: 'checkd', file: null, line: null, column: null, message }],
		warnings: [],
		consoleErrors: [],
		routes: [],
		skipped: [],
		timings: {},
		screenshots: [],
		thumbnails: [],
	}
}

// Nobody is reading any more: the cap answered, or the caller hung up. A run still
// in the queue does not start. One under way loses its browser context, because a
// page that never yields answers nothing, and would keep its renderer for good.
function cancel(cancelled) {
	cancelled.value = true
	cancelled.context?.close().catch(() => {})
}

function deadline(promise, ms, cancelled) {
	let timer = null
	const cap = new Promise((_, reject) => {
		timer = setTimeout(() => {
			cancel(cancelled)
			// TIMED_OUT in sketch/checkd.py reads this sentence: change both together.
			reject(new Error(`the ${ms > TIMEOUT_MS ? 'recording' : 'check'} did not finish in ${ms} ms`))
		}, ms)
	})
	return Promise.race([promise, cap]).finally(() => clearTimeout(timer))
}

async function check(request, cancelled) {
	const end = Date.now() + TIMEOUT_MS
	// Layer two, under the route filter in check-lib.mjs. Only the site under
	// test resolves, so prototype JS cannot name an internal host. The rule
	// matches the host string before resolution, so on Chromium 151 it covers a
	// literal IP as well. The route filter stays the control: this one is a
	// browser flag, and its reach can change with a Chromium version.
	const { url, rule } = hostRewrite(request.url, request.host)
	const launch = () => getBrowser(rule && `${rule},MAP * ~NOTFOUND`)

	// The hard cap covers the browser launch and the queue wait as well, so a
	// caller blocked on one HTTP call always gets an answer.
	const options = {
		screenshot: request.screenshot,
		thumbnails: request.thumbnails,
		routes: request.routes,
		viewport: request.viewport,
		fullPage: request.fullPage,
	}
	return await deadline(queued(launch, url, options, cancelled, end), end - Date.now(), cancelled)
}

async function queued(launch, url, options, cancelled, end) {
	await checks.acquire()
	try {
		// The cap already answered this caller while the check sat in the queue.
		// Give the browser slot back rather than spend it on a dead read.
		if (cancelled.value) return bootFailed('cancelled')
		const browser = await launch()
		// What is left of the cap, not the whole of it: the walk stops in time to answer.
		return await runCheck(browser, { url, ...options, timeoutMs: end - Date.now(), onContext: (context) => (cancelled.context = context) })
	} finally {
		checks.release()
	}
}

// The time starts when the recording does: a job may wait for the one before it. `only: 'flows'` is an agent asking
// whether the flows it wrote work, so it is a check: it has a check's lane and a check's time. `only: 'views'` is the
// second part, from the `plan` in the answer to the first.
async function record(request, cancelled) {
	const { url, rule } = hostRewrite(request.url, request.host)
	const only = ['flows', 'views'].includes(request.only) ? request.only : 'all'
	const [line, ms] = { flows: [checks, TIMEOUT_MS], views: [views, VIEWS_MS], all: [records, RECORD_MS] }[only]
	try {
		await line.acquire()
	} catch {
		return { status: 'busy', errors: [] }
	}
	try {
		if (cancelled.value) return { status: 'busy', errors: [] }
		let browser = null
		try {
			browser = await getBrowser(rule && `${rule},MAP * ~NOTFOUND`)
		} catch {
			// This service's own trouble. What goes wrong from here on is told as the Prototype's.
			return { status: 'busy', errors: [] }
		}
		const options = { url, timeoutMs: ms, onContext: (context) => (cancelled.context = context) }
		const run = only === 'views' ? runViews(browser, { ...options, plan: request.plan }) : runRecord(browser, { ...options, only })
		return await deadline(run, ms + (only === 'flows' ? 0 : 15000), cancelled)
	} finally {
		line.release()
	}
}

// --------------------------------------------------------------- the wire
function readBody(req, most) {
	return new Promise((resolve, reject) => {
		let raw = ''
		req.on('data', (chunk) => {
			raw += chunk
			if (raw.length > most) reject(new Error('the request body is too large'))
		})
		req.on('end', () => resolve(raw))
		req.on('error', reject)
	})
}

function send(res, code, payload) {
	const json = JSON.stringify(payload)
	res.writeHead(code, {
		'content-type': 'application/json',
		'content-length': Buffer.byteLength(json),
	})
	res.end(json)
}

// A malformed request is the only 5xx-class answer, and it is a 400.
function parse(raw) {
	let request = null
	try {
		request = JSON.parse(raw || '')
	} catch {
		throw new Error('the request body is not JSON')
	}
	if (!request || typeof request !== 'object') throw new Error('the request body is not an object')
	if (typeof request.url !== 'string' || !request.url) throw new Error('url is required')
	try {
		const parsed = new URL(request.url)
		if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') throw new Error('bad protocol')
	} catch {
		throw new Error(`url is not an http URL: ${request.url}`)
	}
	if (request.host !== undefined && typeof request.host !== 'string')
		throw new Error('host must be a string')

	validateCheckOptions(request)
	return request
}

const server = createServer(async (req, res) => {
	const route = req.method === 'POST' && { '/check': check, '/record': record }[(req.url || '').split('?')[0]]
	if (!route) return send(res, 404, { error: 'POST /check and POST /record are the only routes' })

	let request = null
	try {
		request = parse(await readBody(req, route === record ? MAX_PLAN : MAX_BODY))
	} catch (e) {
		return send(res, 400, { error: String(e?.message || e) })
	}

	const cancelled = { value: false, context: null }
	res.on('close', () => res.writableFinished || cancel(cancelled))
	try {
		send(res, 200, await route(request, cancelled))
	} catch (e) {
		send(res, 200, bootFailed(String(e?.message || e)))
	}
})

for (const signal of ['SIGINT', 'SIGTERM']) {
	process.on(signal, async () => {
		server.close()
		for (const browser of browsers.values()) await browser.close().catch(() => {})
		process.exit(0)
	})
}

server.listen(PORT, HOST, () =>
	console.log(
		`sketch-checkd on ${HOST}:${PORT}, concurrency ${CONCURRENCY}, timeout ${TIMEOUT_MS} ms`,
	),
)
