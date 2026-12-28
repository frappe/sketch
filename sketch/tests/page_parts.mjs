// The parts of `sketch:page` in a real browser. `test_page_parts.py` writes the Prototype, reads the JSON this prints on
// stdout and makes the assertions.
//
//   node page_parts.mjs <playwright entry> <host> <port> <viewer path> <sid>
//
// Each case opens a page of its own in the frame document, waits for the styles the Runtime makes after the mount, and
// reads where the sections are, which one the contents list marks, and what the address says.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, viewerPath, sid] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const SETTLE_MS = 500

const answer = { outside: [], errors: [], full: {}, fonts: {} }
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(hash, width = 1280, errors = answer.errors) {
	const context = await browser.newContext({ viewport: { width, height: 800 } })
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	page.fonts = []
	page.on('request', (r) => {
		if (!r.url().startsWith(ORIGIN) && !/^(data|blob):/.test(r.url())) answer.outside.push(r.url())
		if (r.url().includes('.woff2')) page.fonts.push(r.url())
	})
	page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 300)))
	page.on('pageerror', (e) => errors.push(String(e).slice(0, 300)))
	await page.goto(`${ORIGIN}${viewerPath}?frame=1${hash}`, { waitUntil: 'load', timeout: BOOT_MS })
	await page.waitForFunction(() => window.__sketch?.status, null, { timeout: BOOT_MS })
	await page.waitForTimeout(SETTLE_MS)
	return page
}

const state = (page) =>
	page.evaluate(() => ({
		hash: location.hash,
		marked: document.querySelector('nav [aria-current]')?.textContent.trim(),
		navBottom: document.querySelector('nav')?.getBoundingClientRect().bottom,
		tops: Object.fromEntries([...document.querySelectorAll('section[id]')].map((s) => [s.id, Math.round(s.getBoundingClientRect().top)])),
	}))

const parts = (page) =>
	page.evaluate(() => {
		const column = document.querySelector('main').getBoundingClientRect()
		const shown = (e) => e.getClientRects().length > 0
		const lefts = (id) => new Set([...document.querySelectorAll(`#${id} li`)].map((li) => Math.round(li.getBoundingClientRect().left))).size
		const share = (e, prop) => Math.round((parseFloat(getComputedStyle(e)[prop]) / e.parentElement.clientWidth) * 100)
		const facts = [...document.querySelectorAll('#rows li:first-child > span')].slice(0, 2)
		const pen = [...document.querySelectorAll('#six .page-pen')].find(shown)
		const past = [...document.querySelectorAll('header *, main *')].filter((e) => {
			// The table scrolls sideways on its own, and a pen line may cross the edge of its box.
			if (!shown(e) || e.closest('.overflow-x-auto') || e.closest('svg')) return false
			const r = e.getBoundingClientRect()
			return r.right > column.right + 1 || r.left < column.left - 1
		})
		return {
			past: past.map((e) => `${e.tagName} ${e.textContent.slice(0, 40)}`),
			scrollWidth: document.documentElement.scrollWidth,
			factLines: facts.map((e) => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight))),
			penBottom: pen.getBoundingClientRect().bottom,
			stepTop: document.querySelector('#six ol').getBoundingClientRect().top,
			sixLefts: lefts('six'),
			twelveLefts: lefts('twelve'),
			zeroBar: document.querySelector('#zero [aria-hidden] > div').getBoundingClientRect().width,
			bars: [...document.querySelectorAll('#bars [aria-hidden] > div')].map((e) => share(e, 'width')),
			spans: [...document.querySelectorAll('#spans [role=img] > span')].map((e) => `${share(e, 'left')}/${share(e, 'width')}`),
		}
	})

try {
	const long = await open('#/?day=2#causes')
	answer.opened = await state(long)
	answer.fonts.long = long.fonts

	answer.last = await state(await open('#/?day=2#next'))
	answer.phone = await state(await open('#/?day=2#causes', 390))

	const picked = await open('#/report/2026?day=2')
	await picked.getByRole('navigation').getByRole('link', { name: 'Stops' }).click()
	await picked.waitForTimeout(SETTLE_MS)
	answer.picked = await state(picked)
	await picked.mouse.move(600, 400)
	await picked.mouse.wheel(0, -20000)
	await picked.waitForTimeout(SETTLE_MS)
	answer.scrolled = await state(picked)

	const followed = await open('#/report/2026?day=2')
	await followed.getByRole('link', { name: 'every stop' }).click()
	await followed.waitForTimeout(SETTLE_MS)
	answer.followed = await state(followed)

	answer.missing = []
	await open('#/missing', 1280, answer.missing)

	for (const width of [390, 640, 1280]) {
		const full = await open('#/full', width)
		answer.full[width] = await parts(full)
		answer.fonts.full = full.fonts
		answer.fonts.loaded = await full.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded' && /Newsreader|Caveat/.test(f.family)).map((f) => f.family.replaceAll('"', '')).sort())
	}
	answer.foldOpened = await (await open('#/full#folded')).evaluate(() => document.querySelector('#folded').closest('details').open)
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
