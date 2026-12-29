// Where the Viewer's toasts stand, in a real browser. `test_toast_place.py` makes the pages, reads the JSON this prints on
// stdout and makes the assertions.
//
//   node toast_place.mjs <playwright entry> <host> <port> <owner sid> <page path> <prototype path> <shots dir>
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, sid, pagePath, designPath, shots] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const HEIGHT = { 1280: 800, 390: 760 }
const answer = { errors: [] }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(path, width, before = async () => {}) {
	const context = await browser.newContext({ viewport: { width, height: HEIGHT[width] }, permissions: ['clipboard-read', 'clipboard-write'] })
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	page.setDefaultTimeout(15000)
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	await before(page)
	await page.goto(ORIGIN + path, { waitUntil: 'load', timeout: BOOT_MS })
	await page.frameLocator('iframe').getByText('Plain card').first().waitFor({ timeout: BOOT_MS })
	await sleep(1500)
	return { context, page, frame: page.frames().find((f) => f.url().includes('frame=1')) }
}
const boxOf = (where, selector) =>
	where.evaluate((s) => {
		const box = document.querySelector(s)?.getBoundingClientRect()
		return box ? { left: box.left, top: box.top, right: box.right, bottom: box.bottom } : null
	}, selector)
const toastBox = (where) => boxOf(where, '[data-sonner-toast][data-front="true"]')
// What a toaster would be given here: a phone never shows the canvas's own toasts long enough to read.
const placeIn = (where, width) =>
	where.evaluate((phone) => {
		const probe = document.createElement('div')
		probe.setAttribute('data-sonner-toaster', '')
		document.body.append(probe)
		const style = getComputedStyle(probe)
		const names = phone ? ['--mobile-offset-bottom', '--mobile-offset-right'] : ['--offset-bottom', '--offset-right']
		// calc() is resolved by giving it to a real length.
		const px = names.map((name) => {
			probe.style.width = style.getPropertyValue(name)
			return Math.round(parseFloat(getComputedStyle(probe).width))
		})
		probe.remove()
		return px
	}, width < 600)
const measure = async (page) => ({ toast: await toastBox(page), corner: await boxOf(page, '[data-pill]'), bar: await boxOf(page, '[data-annotate-bar]') })
// The third mouse click on Comment says its key once, in a toast (never on a tool whose key was pressed).
async function tip(page) {
	for (let i = 0; i < 3; i++) {
		await page.locator('[data-annotate-bar] [role="radio"]').last().click()
		await sleep(150)
	}
	await page.locator('[data-sonner-toast]').first().waitFor()
	await sleep(700)
}

try {
	// ---- A Page's Share dialog: the same toast twice, then two different ones
	for (const width of [1280, 390]) {
		const { context, page } = await open(pagePath, width)
		const share = page.locator('[data-sketch-ui="share"] button')
		const dialog = page.getByRole('dialog', { name: 'Share' })
		await share.click()
		const copy = dialog.getByRole('button', { name: 'Copy link' })
		await copy.click()
		await sleep(500)
		await copy.click()
		await sleep(700)
		answer[`copies${width}`] = await page.locator('[data-sonner-toast]').count()
		answer[`page${width}`] = await measure(page)
		await page.screenshot({ path: `${shots}/toast-one-dialog-${width}.png` })
		await page.keyboard.press('Escape')
		await dialog.waitFor({ state: 'detached' })
		answer[`page${width}Closed`] = await measure(page)
		await page.screenshot({ path: `${shots}/toast-one-${width}.png` })
		await page.reload({ waitUntil: 'load' })

		await share.click({ timeout: BOOT_MS })
		await dialog.getByRole('combobox', { name: 'Invite people' }).fill(`d2t-waiting-${width}@example.com`)
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		await page.locator('[data-sonner-toast]', { hasText: 'Invited' }).waitFor()
		await copy.click()
		await sleep(500)
		await page.screenshot({ path: `${shots}/toast-two-dialog-${width}.png` })
		await page.locator('[data-sonner-toast][data-front="true"]').hover()
		await sleep(700)
		answer[`apart${width}`] = await page.evaluate(() => {
			const [upper, lower] = [...document.querySelectorAll('[data-sonner-toast]')].map((t) => t.getBoundingClientRect()).sort((a, b) => a.top - b.top)
			return Math.round(lower.top - upper.bottom)
		})
		await page.screenshot({ path: `${shots}/toast-two-dialog-hover-${width}.png` })
		await page.keyboard.press('Escape')
		await dialog.waitFor({ state: 'detached' })
		await sleep(300)
		await page.screenshot({ path: `${shots}/toast-two-${width}.png` })
		await context.close()
	}

	// ---- A Prototype with a set in its pill
	{
		const { context, page } = await open(designPath, 1280)
		await page.keyboard.press('n')
		await tip(page)
		answer.design1280 = await measure(page)
		await page.screenshot({ path: `${shots}/toast-prototype-1280.png` })
		// The bar dragged to the corner rests above the pill.
		const bar = await boxOf(page, '[data-annotate-bar]')
		await page.mouse.move(bar.left + 3, bar.top + 19)
		await page.mouse.down()
		await page.mouse.move(1150, 700, { steps: 8 })
		await page.mouse.up()
		await sleep(600)
		answer.design1280BarAbove = await measure(page)
		await page.screenshot({ path: `${shots}/toast-prototype-bar-above-1280.png` })
		await context.close()
	}
	{
		// A toast with no sheet up: Share's code never comes. First on the pill alone, then with the bar open.
		const { context, page } = await open(pagePath, 390, (page) => page.route(/PageShare/, (route) => route.abort()))
		const press = async () => {
			await page.locator('[data-sketch-ui="share"] button').click()
			await page.locator('[data-sonner-toast]').waitFor()
			await sleep(700)
		}
		await press()
		answer.page390NoSheet = await measure(page)
		await page.keyboard.press('n')
		await sleep(500)
		await press()
		answer.design390Bar = await measure(page)
		await page.screenshot({ path: `${shots}/toast-bar-390.png` })
		await context.close()
	}

	// ---- The canvas, with its panel, without it, and on a phone
	const canvas = `${designPath}#/?canvas=set:home/cards`
	for (const [name, width] of [['canvas1280', 1280], ['canvas1280NoPanel', 1280], ['canvas390', 390]]) {
		const { context, page, frame } = await open(canvas, width)
		await frame.locator('[data-canvas-zoom]').waitFor({ state: 'attached', timeout: BOOT_MS })
		await sleep(1500)
		if (name === 'canvas1280NoPanel') {
			await page.getByRole('button', { name: /hide panel/i }).click()
			await sleep(600)
		}
		const seen = { shell: await placeIn(page, width) }
		if (width === 1280) {
			await tip(page)
			seen.toast = await toastBox(page)
			seen.corner = await boxOf(frame, '[data-canvas-zoom]')
			await page.screenshot({ path: `${shots}/toast-${name}.png` })
		}
		await frame.evaluate(() => window.sayHi())
		await sleep(700)
		await page.screenshot({ path: `${shots}/toast-${name}-frame.png` })
		seen.frame = await placeIn(frame, width)
		answer[name] = seen
		await context.close()
	}
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
