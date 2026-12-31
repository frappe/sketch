// checkd against pages that mean harm. `test_checkd_hostile_page.py` reads the JSON this prints and makes the assertions.
//
// The hung page reports itself ready and then loops for ever, so nothing asked of it is answered. With room for one run at a
// time, the run after it only starts when the hung one has truly ended, which means its browser context was closed.
//
//   node checkd_hostile_page.mjs <port for checkd>
import { spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { createServer } from 'node:http'
import { fileURLToPath } from 'node:url'
import { brotliDecompressSync } from 'node:zlib'
import { Bundle } from '../../checkd/copies.mjs'

const PORT = Number(process.argv[2])
const READY = `{ status: 'ok', routes: [], errors: [], warnings: [], consoleErrors: [] }`
// What a page may answer in the recorder's place: a still that runs code where it is drawn, on the site's own origin.
const STILL = `<html xmlns="http://www.w3.org/1999/xhtml"><img src="data:," onerror="new Image().src='/reached'"/><img src="/picture"/><script>1</script><a id="a" href="javascript:1" ping="/ping">a</a><form action="/form"><iframe src="/frame"/><b>words</b></form><img src="sketch-pic-0(%23b)"/><p class="q"><i>in</i><div>block</div></p></html>`
const ANSWER = { map: { theme: 'light', screens: [] }, snaps: { home: { html: STILL, scroll: [] } }, css: '', fonts: '', pictures: ['data:image/svg+xml,x'], box: '' }
// The same in the second part: parts of the page to cut out, two of them with a size no part has.
const CROPS = { fine: [200, 100], huge: [1e7, 1e7], none: [-5, 0] }
const LOT = { ...ANSWER, sets: [], states: [], unfinished: false, done: true, snaps: {}, crops: {} }
for (const [name, size] of Object.entries(CROPS)) Object.assign(LOT, { snaps: { ...LOT.snaps, [name]: ANSWER.snaps.home }, crops: { ...LOT.crops, [name]: { at: [0, 0, 100, 100], size } } })
// Pages that are too large to be kept: one with more elements than any page has, next to one that is kept, and one whose
// pictures do not get smaller when they are packed.
const page = (html) => ({ html: `<html xmlns="http://www.w3.org/1999/xhtml">${html}</html>`, scroll: [] })
const MANY = { ...ANSWER, map: { screens: [] }, snaps: { many: page('<i/>'.repeat(20_001)), few: page('<b>words</b>') } }
const HEAVY = { ...ANSWER, snaps: { heavy: page('<img src="sketch-pic-0"/>') }, pictures: [`data:image/png;base64,${randomBytes(3_300_000).toString('base64')}`] }
// Styles that ask for something, however it is written, next to what may stay. And a text that is one page as it is handed
// over and another once it is read again: its styles end early and what was in them is markup, with the same elements in order.
const FONT = (url) => `@font-face{font-family:x;src:url(${url})}`
const STYLED = {
	...ANSWER,
	css: `@import url(/asked-0);.a{background:url(https://outside.test/asked-1)}.b{background:\\75 rl("/asked-2")}.c::before{content:"url(words)"}.d{mask-image:url("#own")}.e{background:url("sketch-pic-0(%23b)")}.f{--g:url( '/asked-3' )}`,
	fonts: `${FONT('"/sketch-runtime/1.3.0/Inter.var.woff2?v=3.19"')}${FONT('"/sketch-runtime/1.3.0/Inter.var.woff2?reached-4"')}${FONT('/asked-5')}${FONT('data:font/woff2;base64,AAAA')}`,
	snaps: {
		styled: page('<p style="color:red;background:url(/asked-6)">words</p><svg xmlns="http://www.w3.org/2000/svg"><g mask="url(#own)" fill="url(/asked-7)"/></svg><style>i{background:url(/asked-8)}</style>'),
		string: page('<style>i::before{content:"&lt;/style&gt;&lt;img src=/asked-9 onerror=1&gt;&lt;textarea&gt;"}</style><img alt=""/><textarea/>'),
		text: page('<xmp>&lt;/xmp&gt;&lt;img src="/asked-9" onerror="1"&gt;&lt;textarea&gt;</xmp><img alt=""/><textarea/>'),
	},
}
const script = (json) => JSON.stringify(json).replaceAll('</', '<\\/')
const PAGES = {
	'/hung': `<script>let asked = 0; Object.defineProperty(window, '__sketch', { get() { while (asked++) asked = 1; return ${READY} } })</script>`,
	'/still': `<script>window.__sketch = ${READY}; window.__sketchRecord = async () => (${script(ANSWER)})</script>`,
	'/styled': `<script>window.__sketch = ${READY}; window.__sketchRecord = async () => (${script(STYLED)})</script>`,
	'/many': `<script>window.__sketch = ${READY}; window.__sketchRecord = async () => (${script(MANY)})</script>`,
	'/heavy': `<script>window.__sketch = ${READY}; window.__sketchRecord = async () => (${script(HEAVY)})</script>`,
	'/crops': `<script>window.__sketch = ${READY}; window.__sketchRecord = () => {}; window.__sketchViews = async () => (${script(LOT)})</script>`,
	'/busy': `<script>window.__sketch = { ...${READY}, status: 'busy' }</script>`,
	'/busy-list': `<script>window.__sketch = { ...${READY}, status: ['busy'] }</script>`,
	'/stopped-list': `<script>window.__sketch = { ...${READY}, status: [['stopped']] }</script>`,
	'/stopped': `<script>window.__sketch = { ...${READY}, status: 'stopped' }</script>`,
	// One lot after another, each with one still, and never the last.
	'/endless': `<script>window.__sketch = ${READY}; window.__sketchRecord = () => {}; let n = 0; window.__sketchViews = async () => (fetch('/lot?' + n), { ...${script({ ...LOT, done: false, crops: {} })}, snaps: { ['s' + n++]: { html: '<p xmlns="http://www.w3.org/1999/xhtml">' + n + '</p>', scroll: [] } }, pad: 'x'.repeat(20_000_000) })</script>`,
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
	const { status, errors, files, map } = await answer.json()
	const parts = Object.fromEntries(Object.entries(map?.parts ?? {}).map(([key, [n]]) => [key, files[`${n}-p`]]))
	const bundle = Object.keys(files ?? {}).find((key) => key.endsWith('-c'))
	return { status, message: errors?.[0]?.message ?? '', files: Object.keys(files ?? {}), copies: Object.keys(map?.copies ?? {}), photos: map?.photos, unfinished: map?.unfinished, parts, kept: bundle ? brotliDecompressSync(Buffer.from(files[bundle], 'base64')).toString().replace(/^.*\n/, '') : '' }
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
	answers.styled = await ask('/record', { url: at('/styled') })
	answers.many = await ask('/record', { url: at('/many') })
	answers.heavy = await ask('/record', { url: at('/heavy') })
	// One picture, named a hundred times by a page that is small without it.
	const bundle = new Bundle({ css: '', fonts: '', pictures: [`data:image/png;base64,${'A'.repeat(1e6)}`], box: '' })
	answers.bomb = [1, 100].map((times) => bundle.add([{ html: '<img src="sketch-pic-0"/>'.repeat(times), scroll: [] }]))
	// The same with each `&` in it, which is five letters once it is in a page. And styles alone, which every tile works out.
	const drawn = new Bundle({ css: '', fonts: '', pictures: [`data:image/svg+xml,${'&'.repeat(1e6)}`], box: '' })
	answers.escaped = [1, 2].map((times) => drawn.add([{ html: '<img src="sketch-pic-0"/>'.repeat(times), scroll: [] }]))
	answers.sheets = [1e6, 2.1e6].map((size) => new Bundle({ css: 'x'.repeat(size), fonts: '', pictures: [], box: '' }).add([{ html: '<b></b>', scroll: [] }]))
	answers.crops = await ask('/record', { url: at('/crops'), only: 'views', plan: { theme: 'light', sets: [], looks: [] } })
	answers.busy = await ask('/record', { url: at('/busy') })
	answers.busyList = await ask('/record', { url: at('/busy-list') })
	answers.stoppedList = await ask('/record', { url: at('/stopped-list') })
	answers.stopped = await ask('/record', { url: at('/stopped'), only: 'views', plan: { theme: 'light', sets: [], looks: [] } })
	const endless = await ask('/record', { url: at('/endless'), only: 'views', plan: { theme: 'light', sets: [], looks: [] } })
	answers.endless = { status: endless.status, lots: [...reached].filter((url) => url.startsWith('/lot?')).length }
	answers.reached = [...reached].filter((url) => /reached|picture/.test(url))
	console.log(JSON.stringify(answers))
} finally {
	checkd.kill('SIGKILL')
	site.close()
}
process.exit(0)
