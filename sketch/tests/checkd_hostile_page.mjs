// checkd against pages that mean harm. `test_checkd_hostile_page.py` reads the JSON this prints and makes the assertions.
//
// The hung page reports itself ready and then loops for ever, so nothing asked of it is answered. With room for one run at a
// time, the run after it only starts when the hung one has truly ended, which means its browser context was closed.
//
//   node checkd_hostile_page.mjs <port for checkd>
import { spawn } from 'node:child_process'
import { createServer } from 'node:http'
import { fileURLToPath } from 'node:url'

const PORT = Number(process.argv[2])
const READY = `{ status: 'ok', routes: [], errors: [], warnings: [], consoleErrors: [] }`
// What a page may answer in the recorder's place: a still that runs code where it is drawn, on the site's own origin.
const STILL = `<html xmlns="http://www.w3.org/1999/xhtml"><img src="data:," onerror="new Image().src='/reached'"/><img src="/picture"/></html>`
const ANSWER = { map: { theme: 'light', screens: [] }, snaps: { home: { html: STILL, scroll: [] } }, css: '', fonts: '', pictures: [], box: '' }
const PAGES = {
	'/hung': `<script>let asked = 0; Object.defineProperty(window, '__sketch', { get() { while (asked++) asked = 1; return ${READY} } })</script>`,
	'/still': `<script>window.__sketch = ${READY}; window.__sketchRecord = async () => (${JSON.stringify(ANSWER).replaceAll('</', '<\\/')})</script>`,
	'/fine': `<script>window.__sketch = ${READY}</script>`,
}
const reached = new Set()
const site = createServer((req, res) => {
	reached.add(req.url)
	res.writeHead(200, { 'content-type': 'text/html' })
	res.end(`<!doctype html>${PAGES[req.url.split('?')[0]] ?? ''}`)
})
await new Promise((ready) => site.listen(0, '127.0.0.1', ready))
const at = (path) => `http://127.0.0.1:${site.address().port}${path}`

const checkd = spawn(process.execPath, [fileURLToPath(new URL('../../checkd/checkd.mjs', import.meta.url))], {
	env: { ...process.env, SKETCH_CHECKD_PORT: String(PORT), SKETCH_CHECKD_CONCURRENCY: '1', SKETCH_CHECKD_TIMEOUT_MS: '6000', SKETCH_CHECKD_RECORD_TIMEOUT_MS: '6000' },
	stdio: ['ignore', 'pipe', 'inherit'],
})
await new Promise((ready) => checkd.stdout.once('data', ready))

async function ask(route, body, signal) {
	const answer = await fetch(`http://127.0.0.1:${PORT}${route}`, { method: 'POST', body: JSON.stringify(body), signal })
	const { status, errors, files } = await answer.json()
	return { status, message: errors?.[0]?.message ?? '', files: Object.keys(files ?? {}) }
}

try {
	const answers = {
		check: await ask('/check', { url: at('/hung'), screenshot: true }),
		checkAfter: await ask('/check', { url: at('/fine') }),
		flows: await ask('/record', { url: at('/hung'), only: 'flows' }),
		flowsAfter: await ask('/check', { url: at('/fine') }),
	}
	// A caller that hangs up: its recording ends with it, and the lane is free long before the recording's own time is up.
	const gone = new AbortController()
	const left = ask('/record', { url: at('/hung') }, gone.signal).catch(() => null)
	await new Promise((wait) => setTimeout(wait, 1500))
	gone.abort()
	await left
	answers.recordAfter = await ask('/record', { url: at('/fine') })
	answers.still = await ask('/record', { url: at('/still') })
	answers.reached = [...reached].filter((url) => /reached|picture/.test(url))
	console.log(JSON.stringify(answers))
} finally {
	checkd.kill('SIGKILL')
	site.close()
}
process.exit(0)
