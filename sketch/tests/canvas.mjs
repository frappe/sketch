// The Canvas in a real browser. `test_canvas.py` writes the Prototype and its recording, reads the JSON this prints on
// stdout and makes the assertions.
//
//   node canvas.mjs <playwright entry> <json: host, port, viewer, slug, name, sids, csrf, shots>
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, about] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const { host, port, viewer, slug, name, sids, csrf, shots } = JSON.parse(about)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const SETTLE_MS = 600
const HOME = 'src/pages/Home.vue'
const SPEND = '&view=variants&pick=var:spend-summary-xof4'
const tileOf = (option) => `[data-tile-id="var:spend-summary-xof4:${option}"]`

const answer = { errors: [], links: {}, menus: {}, tools: {} }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function visit(who) {
	const context = await browser.newContext({ viewport: { width: 1280, height: 800 } })
	if (sids[who]) await context.addCookies([{ name: 'sid', value: sids[who], url: ORIGIN }])
	const page = await context.newPage()
	page.on('pageerror', (e) => answer.errors.push(`${who}: ${String(e).slice(0, 300)}`))
	return page
}
// A page of its own each time: a hash alone would not load it.
async function go(page, rest) {
	await page.goto('about:blank')
	await page.goto(`${ORIGIN}${viewer}${rest}`, { waitUntil: 'load', timeout: BOOT_MS })
}
const onCanvas = (page) => page.locator('[data-tile-id]').first().waitFor({ timeout: BOOT_MS })
async function canvas(page, query = '') {
	await go(page, `?map=1${query}`)
	await onCanvas(page)
	await sleep(SETTLE_MS)
}
const onPrototype = (page) => page.getByRole('link', { name: 'Canvas' }).waitFor({ timeout: BOOT_MS })
async function place(page) {
	await onCanvas(page)
	await sleep(SETTLE_MS)
	const q = new URL(page.url()).searchParams
	return ['view', 'pick', 'at'].map((key) => q.get(key))
}
const back = (page) => page.getByRole('link', { name: 'Back to prototype' }).first().getAttribute('href')
const tiles = (page) => page.locator('[data-tile-id^="var:spend-summary-xof4:"]').evaluateAll((all) => all.map((t) => t.getAttribute('data-tile-id').split(':')[2]).map((w) => w[0].toUpperCase() + w.slice(1)))
const isDefault = (page) => page.locator('[data-tile-id^="var:spend-summary-xof4:"]:has-text("Default")').evaluateAll((all) => all.map((t) => t.getAttribute('data-tile-id').split(':')[2]).map((w) => w[0].toUpperCase() + w.slice(1)))
async function source(page) {
	const r = await page.request.get(`${ORIGIN}/api/method/sketch.api.read_prototype_file?slug=${slug}&path=${encodeURIComponent(HOME)}`)
	return (await r.json()).message?.content ?? ''
}
async function call(page, method, fields = {}) {
	const r = await page.request.post(`${ORIGIN}/api/method/sketch.viewer_api.${method}`, { form: { name, ...fields }, headers: { 'X-Frappe-CSRF-Token': csrf } })
	return (await r.json()).message
}
async function menu(page, option) {
	await page.locator(tileOf(option)).click({ button: 'right' })
	await page.locator('[role="menu"]').first().waitFor({ timeout: 10000 })
	await sleep(400) // an item acts only on a press 300 ms after the menu opened
	return (await page.locator('[role="menuitem"]').allInnerTexts()).map((t) => t.split('\n')[0].trim())
}
const choose = (page, item) => page.getByRole('menuitem', { name: item }).click()
const said = (page, words) => page.locator('[data-sonner-toast]', { hasText: words }).first().waitFor({ timeout: 20000 })
async function undo(page, words, after) {
	await page.locator('[data-sonner-toast]', { hasText: words }).getByRole('button', { name: 'Undo' }).click()
	await said(page, after)
	await sleep(SETTLE_MS)
}
async function question(page) {
	const dialog = page.getByRole('dialog')
	await dialog.waitFor({ timeout: 10000 })
	await sleep(300)
	return {
		title: (await dialog.locator('h3').textContent()).trim(),
		words: (await dialog.innerText()).replace(/\s+/g, ' '),
		focused: await page.evaluate(() => document.activeElement?.textContent.trim() ?? ''),
	}
}

try {
	const owner = await visit('owner')

	// ---- The ways in. The canvas was once drawn over the prototype, and its links are in chats and mails.
	for (const [key, hash] of Object.entries({
		set: '#/two?canvas=set:two/layout',
		option: '#/?canvas=opt:home/spend-summary/bars',
		page: '#/?canvas=page:/leads',
	})) {
		await go(owner, hash)
		answer.links[key] = await place(owner)
	}
	await go(owner, '#/two')
	await onPrototype(owner)
	await owner.evaluate(() => (location.hash = '#/two?canvas=set:two/layout'))
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	answer.links.typed = await place(owner)

	for (const [key, hash] of Object.entries({ demo: '#/', demoStates: '#/leads' })) {
		await go(owner, hash)
		await onPrototype(owner)
		await owner.getByRole('button', { name: 'Demo' }).click()
		await owner.screenshot({ path: `${shots}/${key}.png` })
		await owner.getByRole('button', { name: 'Open canvas' }).click()
		await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
		answer.links[key] = await place(owner)
	}
	await go(owner, '#/two')
	await onPrototype(owner)
	await owner.getByRole('link', { name: 'Canvas' }).click()
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	answer.links.pill = await place(owner)
	answer.pillBack = await back(owner)

	// ---- A comment on an option, and the way back to it
	await canvas(owner, SPEND)
	await owner.locator(tileOf('bars')).click()
	answer.back = await back(owner)
	await owner.keyboard.press('Escape')
	await owner.getByRole('button', { name: 'Comment', exact: true }).click()
	await owner.locator(tileOf('bars')).click()
	await sleep(400)
	await owner.keyboard.type('Too busy for a summary')
	await owner.keyboard.press('Meta+Enter')
	await sleep(1500)
	await owner.screenshot({ path: `${shots}/comment.png` })
	answer.thread = (await call(owner, 'comments_list')).threads[0]
	// From the prototype's own page, as a mail or a badge has it.
	await go(owner, `?comment=${answer.thread.id}`)
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	const box = owner.getByRole('dialog').filter({ hasText: 'Too busy' }).or(owner.locator('[data-comment-box]')).first()
	await box.waitFor({ timeout: BOOT_MS }).catch(() => {})
	answer.commentLink = { place: await place(owner), box: (await box.count()) ? await box.innerText() : '' }
	await owner.screenshot({ path: `${shots}/comment-link.png` })

	// ---- A note on an option
	await canvas(owner, '&view=variants&pick=var:layout-ijc3')
	await owner.getByRole('button', { name: 'Note', exact: true }).click()
	await owner.locator('[data-tile-id="var:layout-ijc3:roomy"]').click()
	await sleep(400)
	await owner.keyboard.type('Shorter rows please')
	await owner.keyboard.press('Meta+Enter')
	await sleep(2000)
	answer.notes = (await call(owner, 'load_annotations')).annotations.notes

	// ---- What the owner can do with an option
	await canvas(owner, SPEND)
	answer.menus.owner = await menu(owner, 'bars')
	await owner.screenshot({ path: `${shots}/menu.png` })
	await choose(owner, 'Make default')
	await said(owner, 'Bars')
	await sleep(SETTLE_MS)
	answer.madeDefault = { badge: await isDefault(owner), source: await source(owner) }
	await undo(owner, 'Bars', 'Default restored')
	answer.defaultUndone = { badge: await isDefault(owner), source: await source(owner) }

	await canvas(owner, SPEND)
	await menu(owner, 'bars')
	await choose(owner, 'Delete variant')
	answer.delete = await question(owner)
	await owner.screenshot({ path: `${shots}/delete.png` })
	await owner.keyboard.press('Escape')
	await owner.getByRole('dialog').waitFor({ state: 'detached', timeout: 10000 })
	answer.delete.escapeCancels = (await tiles(owner)).length === 4
	await menu(owner, 'bars')
	await choose(owner, 'Delete variant')
	await owner.getByRole('dialog').getByRole('button', { name: 'Delete' }).click()
	await said(owner, 'Deleted Bars')
	await sleep(SETTLE_MS)
	answer.deleted = { tiles: await tiles(owner), source: await source(owner) }
	await undo(owner, 'Deleted Bars', 'Restored Bars')
	answer.deleteUndone = { tiles: await tiles(owner), source: await source(owner) }

	await canvas(owner, SPEND)
	await menu(owner, 'totals')
	await choose(owner, 'Keep only this')
	answer.keep = await question(owner)
	await owner.getByRole('dialog').getByRole('button', { name: 'Keep only this' }).click()
	await said(owner, 'Kept Totals')
	await sleep(SETTLE_MS)
	answer.kept = { tiles: await tiles(owner), source: await source(owner) }
	await undo(owner, 'Kept Totals', 'Options restored')
	answer.keepUndone = { tiles: await tiles(owner), source: await source(owner) }

	// ---- A prototype may have a `canvas` of its own in its addresses
	await go(owner, '#/two?canvas=blue')
	await onPrototype(owner)
	answer.ownCanvas = owner.url()

	// ---- Everybody else
	for (const who of ['editor', 'reader', 'guest']) {
		const page = await visit(who)
		await canvas(page, SPEND)
		answer.tools[who] = await page.getByRole('toolbar', { name: 'Tools' }).getByRole('button').evaluateAll((all) => all.map((b) => b.getAttribute('aria-label').split(',')[0]))
		answer.menus[who] = await menu(page, 'bars')
		await page.screenshot({ path: `${shots}/${who}.png` })
		await page.context().close()
	}
} catch (e) {
	answer.fatal = `${e.message}\n${e.stack}`.slice(0, 2000)
	for (const [i, page] of browser.contexts().flatMap((c) => c.pages()).entries()) await page.screenshot({ path: `${shots}/fatal-${i}.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
