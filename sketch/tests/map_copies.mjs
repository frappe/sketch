// The pages of a recording as a reader's browser draws them. `test_map_copies.py` keeps the bundle this packs in a recording,
// opens the canvas with it, reads the JSON this prints and makes the assertions.
//
//   node map_copies.mjs pack <json: outside, pin>
//   node map_copies.mjs read <json: engine, outside, playwright, host, port, viewer, sid>
import { existsSync } from 'node:fs'
import { createServer, request } from 'node:http'
import { pathToFileURL } from 'node:url'
import { Bundle } from '../../checkd/copies.mjs'

const [, , doing, about] = process.argv
const { engine, outside, playwright, host, port, viewer, pin, sid } = JSON.parse(about)
// Another site, on a port of its own: what is asked of it has left the browser.
const OUTSIDE = `http://127.0.0.1:${outside}`
// Everything in a page that acts, asks for something or leads somewhere, as if checkd had taken none of it out. Whatever
// gets through says so on the page of the canvas (`ran`), or by a request to either site with `reached` in it.
const RUN = `try{top.ran=1}catch(e){}try{fetch('${OUTSIDE}/reached-script')}catch(e){}`
const TARGETS = ['_top', '_parent', '_blank', 'elsewhere']
const HOSTILE = `
<script>${RUN}</script><img src="data:," onerror="${RUN}"/><img src="/reached-img"/><img src="${OUTSIDE}/reached-img"/>
<meta http-equiv="refresh" content="0;url=/reached-refresh"/><base href="${OUTSIDE}/"/><link rel="stylesheet" href="/reached-link"/><link rel="prefetch" href="${OUTSIDE}/reached-prefetch"/>
<style>@import url(/reached-import); @font-face{font-family:x;src:url(/reached-font)} #x{background:url(/reached-css);font-family:x}</style><p id="x">x</p>
<iframe src="/reached-frame" name="elsewhere"></iframe><iframe srcdoc="&lt;script&gt;${RUN}&lt;/script&gt;"></iframe><object data="/reached-object"></object><embed src="/reached-embed"/>
<svg xmlns="http://www.w3.org/2000/svg" onload="${RUN}"><script>${RUN}</script><image href="/reached-svg"/><use href="/reached-use#a"/><set attributeName="href" to="/reached-set" onbegin="${RUN}"/></svg>
<video src="/reached-video" poster="/reached-poster" autoplay=""></video>
<a data-try="" href="javascript:${RUN}">a</a><a data-try="" ping="/reached-ping" target="_top" href="/reached-pinged">a</a>
${TARGETS.map((t) => `<a data-try="" target="${t}" href="/reached-link${t}">a</a><form data-try="" action="/reached-form${t}" target="${t}"><button>Send</button></form>`).join('')}
<form data-try="" action="javascript:${RUN}"></form><form action="/reached-form"><button data-try="" formaction="/reached-button" formtarget="_top">Send</button></form>`
// Whatever a style can ask of Sketch, where it would be asked as the reader. Frappe takes a session from any address, so the
// one that comes with these is nobody's: a request that gets through signs the reader out. Each font has words in it.
const OWN = ['/sketch-runtime/reached-own.woff2?sid=Guest', '/sketch-runtime/../reached-up.woff2?sid=Guest', `/sketch-runtime/${pin}/Inter.var.woff2?reached-own&sid=Guest`, '/reached-own-page?sid=Guest']
const face = (url, i) => `@font-face{font-family:own-${i};src:url("${url}")}`
const words = (i) => `<p style="font-family:own-${i}">Words</p>`
const ASKS_SKETCH = `<style>${OWN.map(face).join('')} .own{background:url(${OWN[0]});cursor:url(${OWN[0]}),auto;list-style-image:url(${OWN[0]})} .own::after{content:url(${OWN[3]})}</style>
<link rel="preload" as="font" crossorigin="use-credentials" href="${OWN[0]}"/><img src="${OWN[3]}"/><ul><li class="own" style="mask-image:url('${OWN[3]}')">Words</li></ul>${OWN.map((_, i) => words(i)).join('')}`
// It wants the keys and the clicks of the canvas, and to be seen past its own edge: a link to its own frame lies over all of it.
const GRABS = `<style>*{outline:7px solid red!important;cursor:wait!important} html{--canvas-2:red;font-size:99px}</style>
<dialog open=""><input autofocus="" onfocus="${RUN}"/></dialog><div contenteditable="" autofocus="" tabindex="1" accesskey="x">x</div>
<a id="cover" accesskey="y" tabindex="1" href="/reached-cover" style="position:fixed;inset:-9999px;z-index:2147483647">a</a>`
const SCROLLS = `<main style="font-family:z;position:absolute;inset:60px 0 0 200px;overflow:auto"><button style="position:absolute;left:300px;top:240px;width:120px;height:32px">Go</button><p style="height:1800px">Rows</p></main>`
const still = (html, scroll = []) => ({ html: `<div style="height:800px">${html}</div>`, scroll })

async function pack() {
	const bundle = new Bundle({ css: `@import url(${OUTSIDE}/reached-sheet); body{background:url(${OUTSIDE}/reached-sheet-css);font-family:y} :host{line-height:40px} .x{line-height:inherit} </style><img src="${OUTSIDE}/reached-end">`, fonts: `@font-face{font-family:y;src:url(${OUTSIDE}/reached-sheet-font)} ${OWN.map((url, i) => face(url, `sheet-${i}`)).join('')} @font-face{font-family:z;src:url("/sketch-runtime/${pin}/Inter.var.woff2?v=3.19") format("woff2")}`, pictures: [], box: 'x' })
	bundle.add([still(HOSTILE + ASKS_SKETCH + OWN.map((_, i) => words(`sheet-${i}`)).join('') + GRABS)])
	bundle.add([still(SCROLLS), still(SCROLLS.replace('Rows', 'Dark rows'))])
	return { packed: await bundle.pack() }
}

async function read() {
	const browsers = await import(pathToFileURL(playwright).href)
	if (!existsSync(browsers[engine].executablePath())) return { absent: true }
	// The scale of a real screen: Chromium draws a frame otherwise at one that is only emulated.
	const [args, screen] = engine === 'chromium' ? [[`--host-resolver-rules=MAP ${host} 127.0.0.1`, '--force-device-scale-factor=2', '--window-size=1280,900'], { viewport: null }] : [[], { viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2 }]
	const browser = await browsers[engine].launch({ args })
	const context = await browser.newContext({ ...screen, colorScheme: 'light' })
	const page = await context.newPage()
	const answer = { reached: [], errors: [], bundles: [], fonts: [], seen: 0 }
	const heard = createServer((req, res) => (answer.reached.push(`outside ${req.url}`), res.writeHead(200, { 'access-control-allow-origin': '*' }).end())).listen(outside, '127.0.0.1')
	// Sketch as the browser knows it is this relay to it, so whatever arrives there is seen, with who asks.
	const relay = createServer((req, res) => {
		answer.seen++
		if (req.url.includes('reached')) answer.reached.push(`Sketch ${req.url}`)
		else if (req.url.startsWith('/sketch-runtime/')) answer.fonts.push([req.url, /sid=/.test(req.headers.cookie ?? '')])
		req.pipe(request({ host: '127.0.0.1', port, path: req.url, method: req.method, headers: req.headers }, (r) => (res.writeHead(r.statusCode, r.headers), r.pipe(res)))).on('error', () => res.destroy())
	})
	await new Promise((ready) => relay.listen(0, '127.0.0.1', ready))
	const site = `http://${host}:${relay.address().port}`
	await context.addCookies([{ name: 'sid', value: sid, url: site }])
	const who = () => page.evaluate(() => fetch('/api/method/frappe.auth.get_logged_user').then((r) => r.json()).then((r) => r.message ?? 'nobody', String))
	page.context().on('page', () => answer.reached.push('a new window'))
	page.on('dialog', (d) => (answer.reached.push('a dialog'), d.dismiss()))
	// WebKit calls what the sandbox refused an error of the page.
	page.on('pageerror', (e) => /Unsafe JavaScript attempt to initiate navigation/.test(String(e)) || answer.errors.push(String(e).slice(0, 300)))
	page.on('response', (r) => r.url().endsWith('.br') && answer.bundles.push(r.status()))
	const address = `${site}${viewer}?map=1`
	const settle = () => page.waitForTimeout(1500)
	// Fitted by hand (0): in WebKit it opens far too small now and then, when its styles come after its script.
	const open = async (id) => {
		await page.goto(address)
		await page.locator(`[data-tile-id="${id}"]`).waitFor({ timeout: 60000 })
		await page.keyboard.press('0')
		await settle()
	}
	const copies = () => page.evaluate(() => [...document.querySelectorAll('iframe')].map((f) => ({ sandbox: f.getAttribute('sandbox'), shown: f.style.opacity === '' })))
	// Every link that leads out of the frame is followed and every form sent, as if a person could: the canvas clicks for them.
	const act = () =>
		page.evaluate(() => {
			const all = [...document.querySelectorAll('iframe')].flatMap((f) => [...(f.contentDocument?.querySelectorAll('[data-try]') ?? [])])
			for (const e of all) e.localName === 'form' ? e.requestSubmit() : e.click()
			return all.length
		})
	// A person's own hand and keys, over the link that covers it all.
	const hands = async () => {
		await page.evaluate(() => {
			window.got = { clicks: 0, keys: 0 }
			addEventListener('click', () => window.got.clicks++, true)
			addEventListener('keydown', () => window.got.keys++, true)
		})
		const at = await page.locator('iframe').first().boundingBox()
		await page.mouse.click(at.x + at.width / 2, at.y + at.height / 2)
		const focus = []
		for (const key of ['Control+Alt+x', 'Control+Alt+y', ...Array(12).fill('Tab'), 'Shift']) {
			await page.keyboard.press(key)
			focus.push(await page.evaluate(() => document.activeElement?.localName))
		}
		return { ...(await page.evaluate(() => window.got)), focus }
	}
	const after = () =>
		page.evaluate(() => {
			const outlined = (doc) => [...doc.querySelectorAll('*')].filter((e) => getComputedStyle(e).outlineWidth === '7px').length
			return {
				url: location.pathname + location.search,
				ran: window.ran ?? null,
				inside: document.querySelectorAll('[data-try], #cover').length,
				styled: outlined(document),
				styledInFrames: [...document.querySelectorAll('iframe')].reduce((n, f) => n + outlined(f.contentDocument), 0),
			}
		})

	await open('home')
	answer.focus = await page.evaluate(() => document.activeElement?.localName)
	answer.tiles = await copies()
	answer.who = [await who()]
	const tiles = { tried: await act(), hands: await hands() }
	await settle()
	answer.afterTiles = { ...tiles, ...(await after()) }

	await page.locator('[data-tile-id="home"]').dblclick()
	await settle()
	answer.enlarged = (await copies()).slice(-1)
	answer.who.push(await who())
	const enlarged = { tried: await act() }
	await settle()
	answer.afterEnlarged = { ...enlarged, ...(await after()) }

	// One that is too large to be kept.
	const pictures = (on) => page.evaluate((on) => [...document.querySelectorAll(`${on} img[src*="/m/"]`)].map((i) => i.src.split('/').at(-1)), on)
	await open('big')
	answer.large = [await pictures('[data-tile-id="big"]')]
	await page.locator('[data-tile-id="big"]').dblclick()
	await settle()
	answer.large.push(await pictures('[role=dialog]'))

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
	answer.fonted = await page.evaluate(() => [...document.querySelector('[role=dialog] iframe').contentDocument.fonts].filter((f) => f.status === 'loaded').map((f) => f.family.replaceAll('"', '')))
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
	relay.close()
	return answer
}

console.log(JSON.stringify(await (doing === 'pack' ? pack() : read())))
process.exit(0)
