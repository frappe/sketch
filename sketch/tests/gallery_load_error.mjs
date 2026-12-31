// Prototypes when its lists do not load, in a real browser. `test_gallery_load_error.py` makes the people, reads the JSON
// this prints on stdout and makes the assertions. The failures are made here, so the server stays as it is.
//
//   node gallery_load_error.mjs <playwright entry> <setup, as JSON>
//
// `full` owns a Prototype and has one shared with them; `none` has nothing.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const { host, port, full, none, shots } = JSON.parse(setupJson)
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const ORIGIN = `http://${host}:${port}`
const OWN = '**/method/sketch.api.list_prototypes*'
const SHARED = /sketch\.api\.(shared_prototypes|conversations)/
const answer = { errors: [] }
let current = null
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

/** A page whose `lists` fail until `heal()`. */
async function open(sid, width, path, lists, how) {
	const context = await browser.newContext({ viewport: { width, height: 844 } })
	context.setDefaultTimeout(20000)
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	let failing = true
	for (const list of lists)
		await page.route(list, (route) => {
			if (!failing) return route.continue()
			return how === 'offline' ? route.abort() : route.fulfill({ status: 500, contentType: 'application/json', body: '{}' })
		})
	await page.goto(ORIGIN + path, { waitUntil: 'load' })
	await page.locator('[role=alert], article, h2').first().waitFor()
	await page.waitForTimeout(600)
	return { page, heal: () => (failing = false), done: () => context.close() }
}

const read = (page) =>
	page.evaluate(() => ({
		alert: document.querySelector('[role=alert] p')?.textContent.trim() ?? '',
		retries: [...document.querySelectorAll('button')].filter((b) => b.textContent.trim() === 'Try again').length,
		line: document.querySelector('[role=status] p')?.textContent.trim() ?? '',
		cards: document.querySelectorAll('article').length,
		connect: document.body.innerText.includes('Connect your agent'),
		tabs: [...document.querySelectorAll('h1.sr-only ~ div [role="radio"]')].map((r) => r.textContent.trim().replace(/(\D)(\d)/, '$1 $2')),
		marks: Object.keys(localStorage).filter((key) => key.startsWith('sketch-first-use')).length,
	}))

async function retried({ page, heal }, cards) {
	heal()
	await page.getByRole('button', { name: 'Try again' }).click()
	await page.locator('article').nth(cards - 1).waitFor()
	await page.waitForTimeout(400)
	return read(page)
}

try {
	for (const [name, width, how] of [
		['wide', 1440, 'error'],
		['phone', 390, 'offline'],
	]) {
		const all = await open(full, width, '/', [OWN, SHARED], how)
		answer[name] = await read(all.page)
		await all.page.screenshot({ path: `${shots}/gallery-error-${width}.png` })
		answer[`${name}After`] = await retried(all, 2)
		await all.done()
	}

	const own = await open(full, 390, '/', [OWN], 'error')
	answer.own = await read(own.page)
	await own.done()

	const shared = await open(full, 390, '/', [SHARED], 'error')
	answer.shared = await read(shared.page)
	await shared.page.screenshot({ path: `${shots}/gallery-shared-error-390.png`, fullPage: true })
	await shared.page.locator('h1.sr-only ~ div [role="radio"]', { hasText: 'Shared' }).click()
	await shared.page.locator('[role=alert]').waitFor()
	answer.sharedTab = await read(shared.page)
	answer.sharedAfter = await retried(shared, 1)
	await shared.done()

	// Nothing to show and no answer yet: not a new person until a list says so. The page's own poll finds out.
	const empty = await open(none, 390, '/', [OWN, SHARED], 'error')
	answer.empty = await read(empty.page)
	empty.heal()
	await empty.page.getByText('Connect your agent').first().waitFor({ timeout: 40000 })
	answer.emptyAfter = await read(empty.page)
	await empty.done()
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	await current?.screenshot({ path: `${shots}/failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
