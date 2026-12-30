// The route walk of one check, driven against a stub Viewer that boots at once. `test_check_walk.py` reads the JSON
// this prints on stdout and makes the assertions.
//
// The stub answers the four things the walk asks a real Viewer for (`__sketch`, `__sketchGoto`, `__sketchOptions` and
// `__sketchPick`), so each case costs only the time the walk itself takes.
//
//   node check_walk.mjs <playwright entry>
import { createServer } from 'node:http'
import { pathToFileURL } from 'node:url'

import { runCheck } from '../../checkd/check-lib.mjs'

const { chromium } = await import(pathToFileURL(process.argv[2]).href)

/** Runs in the page. `kind` is what every page holds, `options` how many the first page's set has, `stuck` a page that never opens, `font` one whose picture never comes. */
function stub({ routes, kind, options, stuck, font }) {
	const HOLDS = {
		plain: '',
		chart: '<canvas></canvas>',
		late: '<div data-slot="chart-plot" style="height: 100px"></div>',
		lazy: '<div style="height: 6000px"></div><img loading="lazy" src="/never.png" width="10" height="10">',
		pending: '<img src="/never.png" width="10" height="10">',
	}
	const paths = Array.from({ length: routes }, (_, i) => (i ? `/p${i}` : '/'))
	window.opened = []
	window.__sketchGoto = async (path) => {
		location.hash = `#${path}`
		document.body.innerHTML = `<h1>${path}</h1>${HOLDS[kind]}`
		if (path === stuck) for (;;);
		if (path === font) {
			document.head.innerHTML = '<style>@font-face { font-family: late; src: url(/never.png) } h1 { font-family: late }</style>'
		}
		const plot = document.querySelector('[data-slot="chart-plot"]')
		if (plot) setTimeout(() => (plot.innerHTML = '<div _echarts_instance_="1" style="height: 100px; background: red"></div>'), 1500)
	}
	window.__sketchOptions = () => (location.hash === '#/' ? Array.from({ length: options }, (_, i) => ({ link: `card.o${i}`, value: `o${i}`, back: 'a' })) : [])
	// The Viewer writes the option it shows into the address.
	window.__sketchPick = async (set, value) => {
		location.hash = value === 'a' ? '#/' : `#/?v=card.${value}`
	}
	window.__sketchGoto('/')
	window.__sketch = { status: 'ok', errors: [], routes: paths }
}

const CASES = {
	plain: { routes: 20 },
	lazy: { routes: 12, kind: 'lazy' },
	options: { routes: 20, options: 12 },
	pending: { routes: 1, kind: 'pending' },
	late: { routes: 1, kind: 'late' },
	short: { routes: 4, kind: 'chart', options: 3, timeoutMs: 8500 },
	tight: { routes: 6, kind: 'chart', options: 3, timeoutMs: 6000 },
	stuck: { routes: 4, stuck: '/p2', timeoutMs: 5000 },
	font: { routes: 4, font: '/p2', timeoutMs: 5000 },
	cards: { routes: 4, font: '/p2', timeoutMs: 5000, thumbnails: true },
	cut: { routes: 4, kind: 'late', stuck: '/p1', timeoutMs: 5000, thumbnails: true },
}

let page = ''
const server = createServer((request, response) => {
	// A picture that never arrives: the request is left open.
	if (request.url === '/never.png') return
	response.setHeader('content-type', 'text/html')
	response.end(page)
})
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
const url = `http://127.0.0.1:${server.address().port}/`

const browser = await chromium.launch()
const answers = {}
for (const [name, { timeoutMs, thumbnails, ...holds }] of Object.entries(CASES)) {
	page = `<!doctype html><body></body><script>(${stub})(${JSON.stringify({ kind: 'plain', options: 0, stuck: null, ...holds })})</script>`
	const start = Date.now()
	const report = await runCheck(browser, { url, screenshot: true, thumbnails, ...(timeoutMs && { timeoutMs }) })
	const { visited, skipped, status, screenshots } = report
	answers[name] = { ms: Date.now() - start, status, visited, skipped, screenshots: screenshots.length }
}
await browser.close()
server.closeAllConnections()
server.close()
console.log(JSON.stringify(answers))
