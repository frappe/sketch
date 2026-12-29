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

const answer = { outside: [], errors: [], full: {}, fonts: {}, colours: {}, chartRequests: {}, screens: {}, changing: {} }
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(hash, width = 1280, errors = answer.errors, { theme = 'light', before } = {}) {
	const context = await browser.newContext({ viewport: { width, height: 800 } })
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	page.fonts = []
	page.charts = 0
	page.on('request', (r) => {
		if (!r.url().startsWith(ORIGIN) && !/^(data|blob):/.test(r.url())) answer.outside.push(r.url())
		if (r.url().includes('.woff2')) page.fonts.push(r.url())
		if (r.url().includes('frappe-ui-charts')) page.charts += 1
	})
	page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 300)))
	page.on('pageerror', (e) => errors.push(String(e).slice(0, 300)))
	await before?.(page)
	await page.goto(`${ORIGIN}${viewerPath}?frame=1&theme=${theme}${hash}`, { waitUntil: 'load', timeout: BOOT_MS })
	await page.waitForFunction(() => window.__sketch?.status, null, { timeout: BOOT_MS })
	await page.waitForTimeout(SETTLE_MS)
	// A busy machine fetches the fonts later than that.
	await page.evaluate(() => document.fonts.ready.then(() => null))
	return page
}

const state = (page) =>
	page.evaluate(() => ({
		hash: location.hash,
		marked: document.querySelector('nav [aria-current]')?.textContent.trim(),
		navBottom: document.querySelector('nav')?.getBoundingClientRect().bottom,
		tops: Object.fromEntries([...document.querySelectorAll('section[id]')].map((s) => [s.id, Math.round(s.getBoundingClientRect().top)])),
	}))

// How many places the page was seen at on its way, and it has come to rest.
const watchScroll = (page) =>
	page.evaluate(() => {
		window.__at = new Set()
		addEventListener('scroll', () => window.__at.add(Math.round(scrollY)))
	})
async function scrolled(page) {
	await page.waitForFunction(() => {
		const was = window.__was
		window.__was = scrollY
		return scrollY > 0 && was === scrollY
	}, null, { polling: 300, timeout: BOOT_MS })
	return page.evaluate(() => window.__at.size)
}

async function screens(page) {
	const seen = await page.evaluate(() => {
		const box = (e) => e.getBoundingClientRect()
		const [marked, cropped] = ['#marked', '#cropped'].map((id) => document.querySelector(`${id} figure`))
		const off = (figure, i, [x, y, width, height]) => {
			const [shot, loop] = [box(figure.querySelector('button')), box(figure.querySelectorAll('[data-pen=loop]')[i])]
			const want = [shot.left + x * shot.width, shot.top + y * shot.height, shot.left + (x + width) * shot.width, shot.top + (y + height) * shot.height]
			return Math.round(Math.max(...[loop.left, loop.top, loop.right, loop.bottom].map((v, n) => Math.abs(v - want[n]))))
		}
		const things = [...marked.querySelectorAll('li, button')]
		const over = (a, b) => Math.min(box(a).right, box(b).right) - Math.max(box(a).left, box(b).left) > 1 && Math.min(box(a).bottom, box(b).bottom) - Math.max(box(a).top, box(b).top) > 4
		return {
			loopsOff: [off(marked, 0, [0.1, 0.4, 0.2, 0.1]), off(marked, 3, [0.8, 0.9, 0.15, 0.08]), off(cropped, 0, [0.5, 0, 0.5, 1])],
			covered: things.flatMap((a, i) => things.slice(i + 1).filter((b) => over(a, b)).map((b) => `${a.textContent} / ${b.textContent}`)),
			arrows: marked.querySelectorAll('[data-pen=arrow]').length,
			numbers: [...marked.querySelectorAll('span.absolute')].map((e) => e.textContent),
			scrollWidth: document.documentElement.scrollWidth,
		}
	})
	const wide = (selector) => page.evaluate((s) => document.querySelector(s).getBoundingClientRect().width, selector)
	const small = await wide('#marked figure img')
	await page.getByRole('button', { name: 'Open large: Marked' }).click()
	seen.larger = (await wide('dialog[open] img')) > small
	await page.keyboard.press('Escape')
	seen.closed = (await page.locator('dialog[open]').count()) === 0
	return seen
}

// The loops there are after each click, and how far the first is from its place.
async function changing(page) {
	const look = (place) =>
		page.evaluate(([x, y, width, height]) => {
			const box = (e) => e.getBoundingClientRect()
			const figure = document.querySelector('#changing figure')
			const [shot, loops] = [box(figure.querySelector('button')), figure.querySelectorAll('[data-pen=loop]')]
			const loop = box(loops[0])
			const want = [shot.left + x * shot.width, shot.top + y * shot.height, shot.left + (x + width) * shot.width, shot.top + (y + height) * shot.height]
			return { loops: loops.length, off: Math.round(Math.max(...[loop.left, loop.top, loop.right, loop.bottom].map((v, n) => Math.abs(v - want[n])))) }
		}, place)
	const click = async (name) => (await page.getByRole('button', { name, exact: true }).click(), page.waitForTimeout(SETTLE_MS))
	const seen = { first: await look([0.1, 0.1, 0.1, 0.1]) }
	for (const id of ['long', 'tall']) {
		seen[id] = await page.evaluate((i) => document.querySelector(`#${i} figure button`).getBoundingClientRect().toJSON(), id)
	}
	for (const name of ['Fewer', 'More']) {
		await click(name)
		seen[name.toLowerCase()] = await look([0.1, 0.1, 0.1, 0.1])
	}
	await click('Crop')
	seen.crop = await look([0.2, 0.4, 0.2, 0.4])
	const each = (read) => page.evaluate(`Object.fromEntries(['page', 'phone', 'told'].map((id) => [id, (${read})(document.getElementById(id))]))`)
	seen.now = await each(`(e) => Math.round(e.querySelector('button').getBoundingClientRect().width)`)
	seen.offMiddle = await each(`(e) => {
		const whole = e.getBoundingClientRect()
		const [now, , instead] = [...e.querySelector('h3 + div').children].map((c) => c.getBoundingClientRect())
		return Math.round(Math.abs(now.left - whole.left - (whole.right - instead.right)))
	}`)
	return seen
}

const parts = (page) =>
	page.evaluate(() => {
		const column = document.querySelector('main').getBoundingClientRect()
		const shown = (e) => e.getClientRects().length > 0
		const lefts = (id) => new Set([...document.querySelectorAll(`#${id} li`)].map((li) => Math.round(li.getBoundingClientRect().left))).size
		const share = (e, prop) => Math.round((parseFloat(getComputedStyle(e)[prop]) / e.parentElement.clientWidth) * 100)
		const spans = (id) => [...document.querySelectorAll(`#${id} [role=img] > span`)].map((e) => `${share(e, 'left')}/${share(e, 'width')}`)
		const marks = (id) => document.getElementById(id).innerHTML.replace(/ class="[^"]*"|<!--.*?-->/g, '')
		// The tip of the arrow is 11px in from the end of the pen's drawing.
		const red = document.querySelector('#midnight [role=img] > span:last-child').getBoundingClientRect()
		const tip = document.querySelector('#midnight .page-pen svg').getBoundingClientRect().right - 11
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
			drawn: document.getElementById('drawn')?.innerText,
			cellRoom: Math.min(...[...document.querySelectorAll('[role=cell]')].map((c) => c.closest('[role=row]').getBoundingClientRect().height - c.getBoundingClientRect().height)),
			marks: marks('marks'),
			star: marks('star'),
			zeroBars: document.querySelectorAll('#zero [aria-hidden]').length,
			bars: [...document.querySelectorAll('#bars [aria-hidden]')].map((e) => share(e, 'width')),
			spans: spans('spans'),
			midnight: spans('midnight'),
			late: spans('late'),
			before: spans('before'),
			penOff: Math.abs(tip - (red.left + red.right) / 2),
		}
	})

// The bars of `#bars` and the red dot of `#six`, against the two colours by their names in frappe-ui's stylesheet.
const colours = (page) =>
	page.evaluate(() => {
		const probe = document.body.appendChild(document.createElement('i'))
		const named = (slot) => ((probe.style.background = `var(--chart-categorical-${slot})`), getComputedStyle(probe).backgroundColor)
		const painted = (selector) => [...new Set([...document.querySelectorAll(selector)].map((e) => getComputedStyle(e).backgroundColor))]
		return { slot1: named(1), slot9: named(9), blue: painted('#bars [aria-hidden]'), red: painted('#six li:last-child > [aria-hidden]') }
	})

// The charts arrive late, on a machine whose fonts have no Chinese: there a missing letter is a narrow box, and ECharts
// takes the height of its text from the width of that letter.
async function slow(page) {
	await page.route(/frappe-ui-charts/, async (route) => (await new Promise((r) => setTimeout(r, 1500)), route.continue()))
	await page.addInitScript(() => {
		const measure = Element.prototype.getBoundingClientRect
		Element.prototype.getBoundingClientRect = function () {
			return this.textContent === '国' ? { width: 5 } : measure.call(this)
		}
	})
}

const charts = (page) =>
	page.evaluate(() => {
		const ids = ['week', 'small', 'fortnight', 'month']
		const each = (read) => Object.fromEntries(ids.map((id) => [id, read(document.getElementById(id))]))
		const texts = (box) => [...box.querySelectorAll('svg text')]
		const letters = (box) => texts(box).filter((t) => /^[A-Z]/.test(t.textContent))
		// A bar is 16 to 32px wide and closed. Nothing else in the picture is.
		const bars = (box) => [...box.querySelectorAll('svg path')].filter((p) => /^#|^rgb/.test(p.getAttribute('fill') ?? '') && p.getBoundingClientRect().height > 0.5)
		return {
			bars: each((box) => bars(box).length),
			names: each((box) => letters(box).map((t) => t.textContent)),
			cut: Math.max(...ids.map((id) => document.getElementById(id)).map((box) => Math.max(...letters(box).map((t) => t.getBoundingClientRect().bottom)) - box.querySelector('svg').getBoundingClientRect().bottom)),
			above: each((box) => {
				const top = Math.min(...bars(box).map((b) => b.getBoundingClientRect().top))
				return texts(box).some((t) => !letters(box).includes(t) && t.getBoundingClientRect().left > box.getBoundingClientRect().left + 45 && t.getBoundingClientRect().bottom <= top + 2)
			}),
			legends: each((box) => [...box.querySelectorAll('[data-slot=chart-legend] button')].filter((b) => b.checkVisibility() && !b.closest('[inert]')).map((b) => b.textContent.trim()).join('')),
			text: [...document.querySelectorAll('#week li')].map((li) => li.textContent),
		}
	})

try {
	const long = await open('#/?day=2#causes')
	answer.opened = await state(long)
	answer.fonts.long = long.fonts
	answer.chartRequests.long = long.charts

	answer.last = await state(await open('#/?day=2#next'))
	answer.phone = await state(await open('#/?day=2#causes', 390))

	const picked = await open('#/report/2026?day=2')
	await watchScroll(picked)
	await picked.getByRole('navigation').getByRole('link', { name: 'Stops' }).click()
	answer.way = await scrolled(picked)
	answer.picked = await state(picked)
	await picked.mouse.move(600, 400)
	await picked.mouse.wheel(0, -20000)
	await picked.waitForTimeout(SETTLE_MS)
	answer.scrolled = await state(picked)

	const followed = await open('#/report/2026?day=2')
	await watchScroll(followed)
	await followed.getByRole('link', { name: 'every stop' }).click()
	await scrolled(followed)
	answer.followed = await state(followed)

	// Someone who asked their computer for less motion is there at once.
	const still = await open('#/report/2026?day=2')
	await still.emulateMedia({ reducedMotion: 'reduce' })
	await watchScroll(still)
	await still.getByRole('navigation').getByRole('link', { name: 'Stops' }).click()
	answer.stillWay = await scrolled(still)

	answer.missing = []
	await open('#/missing', 1280, answer.missing)

	for (const width of [390, 640, 1280]) {
		const full = await open('#/full', width)
		answer.full[width] = await parts(full)
		answer.fonts.full = full.fonts
		answer.chartRequests.full = full.charts
		answer.colours.light = await colours(full)
		answer.fonts.loaded = await full.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded' && /Newsreader|Caveat/.test(f.family)).map((f) => f.family.replaceAll('"', '')).sort())
	}
	for (const width of [390, 1280]) answer.screens[width] = await screens(await open('#/screens', width))
	for (const width of [390, 1280]) answer.changing[width] = await changing(await open('#/changing', width))
	answer.badScreens = []
	await open('#/bad-screens', 1280, answer.badScreens)
	answer.colours.dark = await colours(await open('#/full', 1280, answer.errors, { theme: 'dark' }))

	const chart = await open('#/chart', 1280, answer.errors, { before: slow })
	const before = await chart.locator('main svg').count()
	await chart.evaluate(() => window.__sketchGoto('/chart'))
	answer.chart = { before, ...(await charts(chart)) }
	answer.chartRequests.chart = chart.charts
	answer.foldOpened = await (await open('#/full#folded')).evaluate(() => document.querySelector('#folded').closest('details').open)
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
