// The pages of a recording as a reader's browser draws them. `test_map_copies.py` keeps the bundle this packs in a recording,
// opens the canvas with it, reads the JSON this prints and makes the assertions.
//
//   node map_copies.mjs pack <json: outside>
//   node map_copies.mjs read <json: outside, playwright, host, port, viewer>
import { createServer } from 'node:http'
import { pathToFileURL } from 'node:url'
import { Bundle } from '../../checkd/copies.mjs'

const [, , doing, about] = process.argv
const { outside, playwright, host, port, viewer } = JSON.parse(about)
// Another site, on a port of its own: what is asked of it has left the browser.
const OUTSIDE = `http://127.0.0.1:${outside}`
// Everything in a page that acts, asks for something or leads somewhere, as if checkd had taken none of it out. Whatever
// gets through says so on the page of the canvas (`ran`), or by a request to either site with `reached` in it.
const RUN = "try{top.ran=1}catch(e){}try{fetch('${OUTSIDE}/reached-script')}catch(e){}"
const HOSTILE = `
<script>${RUN}</script><img src="data:," onerror="${RUN}"/><img src="/reached-img"/><img src="${OUTSIDE}/reached-img"/>
<meta http-equiv="refresh" content="0;url=/reached-refresh"/><base href="${OUTSIDE}/"/><link rel="stylesheet" href="/reached-link"/>
<style>@import url(/reached-import); @font-face{font-family:x;src:url(/reached-font)} #x{background:url(/reached-css);font-family:x}</style><p id="x">x</p>
<iframe src="/reached-frame"></iframe><iframe srcdoc="&lt;script&gt;${RUN}&lt;/script&gt;"></iframe><object data="/reached-object"></object><embed src="/reached-embed"/>
<svg xmlns="http://www.w3.org/2000/svg" onload="${RUN}"><script>${RUN}</script><image href="/reached-svg"/><use href="/reached-use#a"/></svg>
<video src="/reached-video" poster="/reached-poster"></video><input autofocus="" onfocus="${RUN}"/>
<a id="js" href="javascript:${RUN}">a</a><a id="top" target="_top" href="/reached-top">a</a><a id="new" target="_blank" href="/reached-new">a</a><a id="ping" ping="/reached-ping" href="#x">a</a>
<form id="form" action="/reached-form" target="_top"><button>Send</button></form>`
const SCROLLS = `<main style="position:absolute;inset:60px 0 0 200px;overflow:auto"><button style="position:absolute;left:300px;top:240px;width:120px;height:32px">Go</button><p style="height:1800px">Rows</p></main>`
const still = (html, scroll = []) => ({ html: `<div style="height:800px">${html}</div>`, scroll })

async function pack() {
	const bundle = new Bundle({ css: `@import url(${OUTSIDE}/reached-sheet); body{background:url(${OUTSIDE}/reached-sheet-css);font-family:y} :host{line-height:40px} .x{line-height:inherit} </style><img src="${OUTSIDE}/reached-end">`, fonts: `@font-face{font-family:y;src:url(${OUTSIDE}/reached-sheet-font)} @font-face{font-family:z;src:url("/sketch-runtime/ours.woff2")}`, pictures: [], box: 'x' })
	bundle.add([still(HOSTILE)])
	bundle.add([still(SCROLLS), still(SCROLLS.replace('Rows', 'Dark rows'))])
	return { packed: await bundle.pack() }
}

async function read() {
	const { chromium } = await import(pathToFileURL(playwright).href)
	const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`, '--force-device-scale-factor=2', '--window-size=1280,900'] })
	const page = await (await browser.newContext({ viewport: null, colorScheme: 'light' })).newPage()
	const answer = { reached: [], errors: [], bundles: [], fonts: [] }
	const heard = createServer((req, res) => (answer.reached.push(`outside ${req.url}`), res.writeHead(200, { 'access-control-allow-origin': '*' }).end())).listen(outside, '127.0.0.1')
	// One the browser refused is told of too, and was never sent.
	page.context().on('response', (r) => r.url().includes('reached') && answer.reached.push(r.url()))
	page.context().on('response', (r) => r.url().includes('/sketch-runtime/') && answer.fonts.push(r.url()))
	page.context().on('page', () => answer.reached.push('a new window'))
	page.on('dialog', (d) => (answer.reached.push('a dialog'), d.dismiss()))
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	page.on('response', (r) => r.url().endsWith('.br') && answer.bundles.push(r.status()))
	const address = `http://${host}:${port}${viewer}?map=1`
	const settle = () => page.waitForTimeout(1500)
	const copies = () => page.evaluate(() => [...document.querySelectorAll('iframe')].map((f) => ({ sandbox: f.getAttribute('sandbox'), shown: f.style.opacity === '', closed: !f.contentDocument })))
	const act = async () => {
		for (const frame of page.frames().filter((f) => f !== page.mainFrame()))
			await frame.evaluate(() => ['js', 'top', 'new', 'ping'].forEach((id) => document.getElementById(id)?.click()) ?? document.getElementById('form')?.requestSubmit()).catch(() => {})
	}
	const unmoved = () => page.evaluate(() => ({ url: location.pathname + location.search, ran: window.ran ?? null, inside: document.querySelectorAll('#js, #form, form[action*=reached]').length }))

	await page.goto(address)
	await page.locator('[data-tile-id="home"]').waitFor({ timeout: 60000 })
	await settle()
	answer.tiles = await copies()
	await act()
	await settle()
	answer.afterTiles = await unmoved()

	await page.locator('[data-tile-id="home"]').dblclick()
	await settle()
	answer.enlarged = (await copies()).filter((c) => !c.closed)
	await act()
	await settle()
	answer.afterEnlarged = await unmoved()

	// A step of a flow: the page scrolls under the wheel, and the glow stays on its control.
	await page.goto(`${address}&view=flows`)
	await page.locator('[data-tile-id="step-0"]').dblclick()
	await settle()
	const gap = () =>
		page.evaluate(() => {
			const frame = document.querySelector('[role=dialog] iframe')
			const [f, b, g] = [frame.getBoundingClientRect(), frame.contentDocument.querySelector('button').getBoundingClientRect(), document.querySelector('.next-glow').getBoundingClientRect()]
			const k = f.width / 1280
			return { top: Math.round(b.top), off: [f.left + b.left * k - g.left, f.top + b.top * k - g.top, g.right - f.left - b.right * k, g.bottom - f.top - b.bottom * k] }
		})
	answer.glow = [await gap()]
	await page.mouse.move(640, 450)
	await page.mouse.wheel(0, 100)
	await settle()
	answer.glow.push(await gap())
	answer.line = await page.frameLocator('[role=dialog] iframe').locator('p').evaluate((p) => getComputedStyle(p).lineHeight)
	answer.words = [await page.frameLocator('[role=dialog] iframe').locator('p').innerText()]
	await page.keyboard.press('Escape')
	await settle()
	await page.getByRole('button', { name: /dark/i }).first().click()
	await settle()
	await page.locator('[data-tile-id="step-0"]').dblclick()
	await settle()
	answer.words.push(await page.frameLocator('[role=dialog] iframe').locator('p').innerText())
	await browser.close()
	heard.close()
	return answer
}

console.log(JSON.stringify(await (doing === 'pack' ? pack() : read())))
process.exit(0)
