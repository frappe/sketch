// The organisation screen and the top bar's way to it, in a real browser. `test_organisation_screen.py` makes the
// people and their Prototypes, reads the JSON this prints on stdout and makes the assertions.
//
//   node organisation_screen.mjs <playwright entry> <host> <port> <quiet sid> <busy sid> <none sid> <shots dir>
//
// "quiet" is at an organisation nobody shared with, "busy" at one with 26 shared, "none" at no organisation.
// None of them owns a Prototype or has one shared by invitation.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, quietSid, busySid, noneSid, shots] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const answer = { errors: [] }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
let current = null
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(sid, viewport = { width: 1280, height: 800 }) {
	const context = await browser.newContext({ viewport })
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	// Whether the gallery's tabs were ever on the page while it loaded, and every height the top bar had.
	await page.addInitScript(() => {
		window.__tabs = false
		window.__heights = []
		new MutationObserver(() => {
			if (document.querySelector('h1.sr-only ~ div [role="radio"]')) window.__tabs = true
			const height = document.querySelector('header')?.offsetHeight
			if (height && !window.__heights.includes(height)) window.__heights.push(height)
		}).observe(document, { subtree: true, childList: true, attributes: true, characterData: true })
	})
	return { context, page }
}

// The switcher's middle option comes with the session, and the session is one of the first answers.
async function load(page, path) {
	await page.goto(`${ORIGIN}${path}`, { waitUntil: 'load', timeout: BOOT_MS })
	await page.locator('header [role="radio"], header a[href="/feed"]').first().waitFor({ timeout: BOOT_MS })
	await sleep(1500)
	return read(page)
}

/** Settings -> Work email, to the end. The two calls and the session after them are answered here: no email goes out. */
async function addWorkEmail(page) {
	const email = 'me@work.example'
	const answers = { send_code: { email, resend_in: 7 }, confirm: { email, domain: 'work.example' } }
	let confirmed = false
	await page.route('**/sketch.work_email.*', (route) => {
		const name = route.request().url().split('.').pop()
		confirmed ||= name === 'confirm'
		return route.fulfill({ json: { data: answers[name] } })
	})
	await page.route('**/sketch.api.get_session*', async (route) => {
		const response = await route.fetch()
		const body = await response.json()
		if (confirmed) body.data.organisation = answers.confirm
		return route.fulfill({ response, json: body })
	})
	await load(page, '/settings')
	const dialog = page.getByRole('dialog')
	await dialog.getByRole('button', { name: 'Add' }).click()
	await dialog.getByLabel('Work email').fill(email)
	await dialog.getByRole('button', { name: 'Send code' }).click()
	const resend = dialog.getByRole('button', { name: /^Resend/ })
	await resend.waitFor()
	const locked = await resend.innerText()
	await dialog.getByLabel('6-digit code').fill('123456')
	await dialog.getByText(email, { exact: true }).waitFor()
	await sleep(500)
	return {
		locked: locked.trim(),
		toast: await page.getByText('Work email confirmed').count(),
		form: await dialog.getByLabel('6-digit code').count(),
	}
}
const read = (page) =>
	page.evaluate(() => {
		const bar = [...document.querySelectorAll('header [role="radio"]')]
		return {
			path: location.pathname + location.search,
			bar: bar.map((one) => one.innerText.trim()),
			current: bar.find((one) => one.getAttribute('aria-checked') === 'true')?.innerText.trim() ?? '',
			tabs: document.querySelectorAll('h1.sr-only ~ div [role="radio"]').length,
			tabsSeen: window.__tabs,
			barHeights: window.__heights,
			firstUse: /Connect your agent/.test(document.body.innerText),
			cards: document.querySelectorAll('h1.sr-only ~ div div.grid.gap-6 > *').length,
			text: document.body.innerText.slice(0, 3000),
		}
	})

try {
	{
		const { context, page } = await open(quietSid)
		answer.quietHome = await load(page, '/')
		await page.screenshot({ path: `${shots}/organisation-first-use.png` })
		answer.quietScreen = await load(page, '/organisation')
		await page.screenshot({ path: `${shots}/organisation-nothing-shared.png` })
		await context.close()
	}

	{
		const { context, page } = await open(busySid)
		answer.busyHome = await load(page, '/')
		await page.locator('header [role="radio"]').last().click()
		await page.waitForURL('**/organisation')
		await sleep(1500)
		answer.busyPicked = await read(page)
		await page.screenshot({ path: `${shots}/organisation-screen.png` })
		await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
		await page.mouse.wheel(0, 20000)
		await sleep(2500)
		answer.busyScrolled = (await read(page)).cards

		const search = page.getByPlaceholder('Search prototypes')
		await search.fill('Shared 07')
		await sleep(1500)
		answer.busyFound = await page.evaluate(() =>
			[...document.querySelectorAll('h1.sr-only ~ div div.grid.gap-6 > *')].map((c) => c.innerText.match(/Shared \d+/)?.[0]),
		)
		await search.fill('nothing like it')
		await sleep(1500)
		answer.busyNotFound = (await read(page)).text

		// The tabs and the person, alone, together, with a search that finds nothing, and cleared.
		const seen = () =>
			page.evaluate(() => ({
				address: location.search,
				tabs: [...document.querySelectorAll('h1.sr-only ~ div [role="radio"]')].map((t) => t.innerText.replace(/\s+/g, ' ').trim()),
				titles: [...document.querySelectorAll('h1.sr-only ~ div div.grid.gap-6 > *')].map((c) => c.innerText.match(/Shared \d+/)?.[0]),
				text: document.body.innerText.slice(0, 1500),
			}))
		const tabs = page.locator('h1.sr-only ~ div [role="radio"]')
		answer.busyFilters = {}
		await load(page, '/organisation')
		answer.busyFilters.all = await seen()
		await tabs.nth(2).click()
		await sleep(1000)
		answer.busyFilters.pages = await seen()
		await page.screenshot({ path: `${shots}/organisation-pages.png` })
		await load(page, '/organisation')
		await page.getByRole('button', { name: 'Created by' }).or(page.getByText('Created by', { exact: true })).first().click()
		await sleep(400)
		await page.screenshot({ path: `${shots}/organisation-people.png` })
		await page.getByRole('option').last().click()
		await sleep(1000)
		answer.busyFilters.person = await seen()
		await page.screenshot({ path: `${shots}/organisation-person.png` })
		await tabs.nth(2).click()
		await sleep(1000)
		answer.busyFilters.both = await seen()
		await search.fill('nothing like it')
		await sleep(1500)
		answer.busyFilters.none = await seen()
		await page.screenshot({ path: `${shots}/organisation-none.png` })
		await page.getByRole('button', { name: 'Clear filters' }).click()
		await sleep(1500)
		answer.busyFilters.cleared = await seen()
		await load(page, '/organisation?owner=nobody-here')
		answer.busyFilters.unknown = await seen()
		await context.close()
	}

	{
		const { context, page } = await open(noneSid)
		answer.noneScreen = await load(page, '/organisation')
		answer.workEmail = await addWorkEmail(page)
		await context.close()
	}

	// Every width a phone has, and the widths where the names grow back to full.
	answer.busyWidths = []
	for (const width of [320, 390, 640, 767, 768, 1024]) {
		const { context, page } = await open(busySid, { width, height: 844 })
		await load(page, '/organisation')
		answer.busyWidths.push(
			await page.evaluate((width) => {
				const line = document.querySelector('header > div')
				const room = line.getBoundingClientRect()
				const domain = document.querySelector('header [role="radio"] [title]')
				// The bar's own parts, left to right. The header clips, so the page never says they do not fit.
				const parts = [...line.querySelectorAll('header a[href="/"]:not([role]), [role="radio"], button:not([role="radio"])')]
					.map((one) => one.getBoundingClientRect())
					.filter((box) => box.width)
					.sort((one, two) => one.left - two.left)
				return {
					width,
					names: [...document.querySelectorAll('header [role="radio"]')].map((one) => one.innerText.trim()),
					outside: parts.some((box) => box.left < room.left || box.right > room.right),
					overlap: parts.some((box, i) => i > 0 && box.left < parts[i - 1].right - 1),
					title: domain.title,
					domainWidth: domain.clientWidth,
				}
			}, width),
		)
		await page.screenshot({ path: `${shots}/organisation-${width}.png` })
		await context.close()
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	answer.failedAt = current ? current.url() : ''
	await current?.screenshot({ path: `${shots}/organisation-failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
