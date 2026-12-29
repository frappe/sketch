// Every dialog on a phone, in a real browser with touch. `test_phone_dialogs.py` makes the people and the prototypes,
// reads the JSON this prints on stdout and makes the assertions.
//
//   node phone_dialogs.mjs <playwright entry> <setup, as JSON>
//
// A finger is Chrome's own touch input. The keyboard is acted: `visualViewport` is told that one covers the page.
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const setup = JSON.parse(setupJson)
const { chromium, webkit } = await import(pathToFileURL(playwrightEntry).href)

const { host, port, shots } = setup
const ORIGIN = `http://${host}:${port}`
const PHONE = { width: 390, height: 844 }
const SMALL = { width: 320, height: 568 }
const BOOT_MS = 60000
const answer = { errors: [], fits: {} }
let current = null
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(sid = setup.sid, { viewport = PHONE, colorScheme = 'light', before = async () => {} } = {}) {
	const context = await browser.newContext({
		viewport,
		colorScheme,
		deviceScaleFactor: 2,
		hasTouch: true,
		isMobile: true,
		permissions: ['clipboard-read', 'clipboard-write'],
	})
	context.setDefaultTimeout(20000)
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	await context.addInitScript(
		({ scheme, fresh }) => {
			if (window !== top) return // the prototype's own frame has no storage
			localStorage.setItem('theme', scheme)
			// The new person has watched their first prototype being built.
			localStorage.setItem(`sketch-first-use:${fresh}`, 'watching')
		},
		{ scheme: colorScheme, fresh: setup.freshUser },
	)
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	await before(page)
	return { context, page, sheet: page.getByRole('dialog') }
}
async function gallery(sid, options) {
	const opened = await open(sid, options)
	await opened.page.goto(`${ORIGIN}/`, { waitUntil: 'load' })
	await opened.page.getByRole('button', { name: 'New prototype' }).first().waitFor()
	return opened
}

// A page slides in, and a sheet slides away.
const still = () => sleep(450)
const shot = async (page, name) => {
	await still()
	await page.screenshot({ path: `${shots}/${name}.png` })
}
const title = async (sheet) => (await sheet.getByRole('heading', { level: 2 }).first().innerText()).trim()
const back = (sheet) => sheet.getByRole('button', { name: 'Back', exact: true })
const press = (sheet, name) => sheet.getByRole('button', { name, exact: true }).tap()
const goBack = async (sheet) => {
	await back(sheet).tap()
	await still()
	return title(sheet)
}
// Between a toast at the top and the tallest sheet.
const outside = async (page) => {
	await page.touchscreen.tap(195, 74)
	await still()
}
/** How many sheets are left once the one that did its work has slid away. */
const left = async (sheet) => {
	await sheet.waitFor({ state: 'detached', timeout: 5000 }).catch(() => {})
	return sheet.count()
}
const focus = (page) => page.evaluate(() => document.activeElement.getAttribute('aria-label') || document.activeElement.innerText.split('\n')[0].trim())
const scrollTop = (page) => page.evaluate(() => Math.round(document.querySelector('[role="dialog"]').lastElementChild.scrollTop))
const typing = (page) => page.evaluate(() => ['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName))
const toast = (page, text) => page.locator('[data-sonner-toast]', { hasText: text }).first()

/** What a person has in front of them. The buttons are the sheet's own, from the top one down. */
async function seen(page) {
	await still()
	return page.evaluate(() => {
		const shown = (one) => one.getBoundingClientRect().width > 0
		const sheet = document.querySelector('[data-sheet-pages]')
		const box = (one) => one.getBoundingClientRect()
		return {
			title: sheet?.querySelector('h2')?.innerText.trim() ?? '',
			sheets: document.querySelectorAll('[data-sheet-pages]').length,
			dialogs: document.querySelectorAll('[role="dialog"]').length,
			buttons: [...(sheet?.querySelectorAll('.sheet-actions button') ?? [])]
				.filter(shown)
				.sort((a, b) => box(a).top - box(b).top || box(a).left - box(b).left)
				.map((one) => one.innerText.trim()),
			back: [...(sheet?.querySelectorAll('[data-sheet-back]') ?? [])].filter(shown).length,
			source: [...document.querySelectorAll('pre.sketch-code')].filter(shown).length,
			inShell: Boolean(sheet?.closest('[data-annotate-menus]')),
		}
	})
}

/** One finger from a point, by so much, and off. */
async function swipe(page, from, { x = 0, y = 0 }) {
	const cdp = await page.context().newCDPSession(page)
	const at = (part) => [{ x: from.x + x * part, y: from.y + y * part }]
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) })
	for (let step = 1; step <= 12; step++) {
		await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(step / 12) })
		await sleep(16)
	}
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
	await sleep(700)
}
const middle = async (sheet) => {
	const box = await sheet.boundingBox()
	return { x: box.x + box.width / 2, y: box.y + Math.min(box.height / 2, 200) }
}

/** Whether the page on screen is inside the sheet, with nothing to push sideways but a box of code. */
const fits = (page) =>
	page.evaluate(() => {
		const sheet = document.querySelector('[data-sheet-pages]')
		const room = sheet.getBoundingClientRect()
		const code = (one) => one.closest('pre') || one.querySelector(':scope > pre')
		const out = [...sheet.querySelectorAll('button, input, textarea, li, h2, p')]
			.filter((one) => !one.closest('.sr-only') && !code(one))
			.map((one) => ({ box: one.getBoundingClientRect(), what: one.innerText.slice(0, 40) }))
			.filter(({ box }) => box.width && (box.left < room.left - 0.5 || box.right > room.right + 0.5))
			.map(({ what }) => what)
		const sideways = [...sheet.querySelectorAll('*'), document.documentElement].some(
			(one) => !code(one) && one.scrollWidth > one.clientWidth + 1 && ['auto', 'scroll'].includes(getComputedStyle(one).overflowX),
		)
		return { sideways, out, tall: room.height <= innerHeight * 0.901, short: room.height < innerHeight * 0.499 }
	})

// ---- From the gallery's cards
const cardOf = (page, name) => page.locator('article', { has: page.getByRole('heading', { name, exact: true }) })
async function fromCard(page, name, item) {
	await cardOf(page, name).getByRole('button', { name: 'Prototype actions' }).tap()
	await page.getByRole('menuitem', { name: item, exact: true }).tap()
	await page.locator('[data-sheet-pages]').waitFor()
	await still()
}
const tracker = 'Leave tracker'
const versionRow = (sheet, n) => sheet.locator('li', { hasText: new RegExp(`^\\s*Request ${n}:`) })
async function fromVersion(page, sheet, n, item) {
	await versionRow(sheet, n).getByRole('button', { name: 'Version actions' }).tap()
	await page.getByRole('menuitem', { name: item }).tap()
	await still()
}
const rowsOf = (sheet) => sheet.locator('li').first().waitFor()
/** Close to the most a history may use: the only time deleting is offered. */
const nearlyFull = (page) =>
	page.route(/api\.history_usage/, (route) => route.fulfill({ json: { data: { used_bytes: 47 * 1048576, cap_bytes: 50 * 1048576 } } }))
const newPrototype = async (page, sheet) => {
	await page.getByRole('button', { name: 'New prototype' }).first().tap()
	await sheet.getByText('Just describe it').waitFor()
	await still()
}
const idea = (sheet) => sheet.locator('textarea:visible').first()

// ---- In the Viewer shell
async function canvas(page, at) {
	await page.goto(`${ORIGIN}${setup.canvas.path}${at ? `#/?canvas=${at}` : ''}`, { waitUntil: 'load', timeout: BOOT_MS })
	const frame = page.frameLocator('iframe')
	if (at) await frame.locator('[data-tile-id] [data-tile-drawing]').nth(1).waitFor({ state: 'attached', timeout: BOOT_MS })
	await sleep(1200)
	return frame
}
async function onVariant(page, frame, caption, item) {
	const tile = frame.locator('[data-tile-id]').filter({ has: page.frameLocator('iframe').locator('[data-tile-name]', { hasText: new RegExp(`^${caption}$`) }) })
	await tile.locator('[data-tile]').tap()
	await frame.locator('[data-live]').waitFor({ state: 'attached', timeout: BOOT_MS })
	await sleep(1200)
	await frame.locator('[aria-label="Actions for this variant"]').tap()
	await page.getByRole('menu').waitFor()
	await sleep(400) // an item acts only on a press 300 ms after the menu opened
	await page.getByRole('menuitem', { name: item }).tap()
	await page.locator('[data-sheet-pages]').waitFor()
}
const shareOn = (page) => page.locator('[data-sketch-ui="share"] button')
async function ownPage(options = {}) {
	const opened = await open(setup.sid, options)
	await opened.page.goto(ORIGIN + setup.page, { waitUntil: 'load', timeout: BOOT_MS })
	await shareOn(opened.page).waitFor({ timeout: BOOT_MS })
	await opened.page.frameLocator('iframe').getByText('Line 1 of the page.').waitFor({ timeout: BOOT_MS })
	return opened
}
async function sharing(options) {
	const opened = await ownPage(options)
	await shareOn(opened.page).tap()
	await opened.page.locator('[data-sheet-pages]').waitFor()
	await still()
	return opened
}

/** Share in a narrow window with a mouse: how far the sheet follows it after each list, and whether its handle works. */
async function withMouse(browser) {
	const context = await browser.newContext({ viewport: PHONE })
	context.setDefaultTimeout(20000)
	await context.addCookies([{ name: 'sid', value: setup.sid, url: ORIGIN }])
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	await page.goto(ORIGIN + setup.quietPage, { waitUntil: 'load', timeout: BOOT_MS })
	const sheet = page.getByRole('dialog')
	const top = async () => Math.round((await sheet.boundingBox()).y)
	const share = async () => {
		await shareOn(page).click()
		await rowsOf(sheet)
		await still()
	}
	/** The mouse goes down over the sheet from where it opened a list, with no button held. How far the sheet went with it. */
	const passing = async (opener) => {
		await still()
		const before = await top() // a choice's help line may take one line more or less
		const { x, y, width, height } = await opener.boundingBox()
		await page.mouse.move(x + width / 2, y + height / 2)
		await page.mouse.move(x + width / 2, y + height / 2 + 50, { steps: 10 })
		await sleep(600) // it may be sliding shut
		return (await sheet.count()) ? (await top()) - before : 'gone'
	}
	/** Slowly, so it is the distance that counts and not the speed. */
	const drag = async (from, by) => {
		await page.mouse.move(195, from)
		await page.mouse.down()
		for (let step = 1; step <= 12; step++) {
			await page.mouse.move(195, from + (by * step) / 12)
			await sleep(20)
		}
		const held = await top()
		await page.mouse.up()
		await sleep(700)
		return held
	}

	await share()
	const rest = await top()
	// By its handle: a little, and it goes back.
	const seen = { pulled: (await drag(rest + 14, 60)) - rest, sprang: (await top()) - rest, followed: [] }
	const access = sheet.getByRole('combobox', { name: /Who can open it/ })
	// As long as a person holds the button: by then the list is up, and it is the list that hears it let go.
	const slowly = { delay: 150 }
	for (const name of ['Only invited people', 'Public']) {
		await access.click(slowly)
		await page.getByRole('option', { name }).click(slowly)
		seen.followed.push(await passing(access))
		if (seen.followed.at(-1)) return seen
	}
	const role = sheet.locator('li').getByRole('button').first()
	await role.click(slowly)
	await page.getByRole('menuitem').first().waitFor()
	await page.keyboard.press('Escape')
	seen.followed.push(await passing(role))
	if (seen.followed.at(-1)) return seen
	// A finger right after a choice, on a screen that takes both. Only Chrome's can be acted.
	if (browser.browserType() === chromium) {
		await access.click(slowly)
		await page.getByRole('option', { name: 'Public' }).click(slowly)
		await still()
		await swipe(page, { x: 195, y: rest + 14 }, { y: 400 })
		seen.finger = await left(sheet)
		if (seen.finger) return seen
		await share()
	}
	await drag(rest + 14, 400)
	seen.closed = await left(sheet)
	await context.close()
	return seen
}

/** Every dialog and state once more, for looking at. */
async function draw(suffix, viewport, colorScheme) {
	const look = async (name, act, { before, start = (options) => gallery(setup.sid, options) } = {}) => {
		const { context, page, sheet } = await start({ viewport, colorScheme, before })
		await act(page, sheet)
		await shot(page, `${name}-${suffix}`)
		answer.fits[`${name}-${suffix}`] = await fits(page)
		await context.close()
	}
	const never = (what) => (page) => page.route(what, () => {})
	const fails = (what) => (page) => page.route(what, (route) => route.abort())
	const history = async (page, sheet) => {
		await fromCard(page, tracker, 'History')
		await rowsOf(sheet)
	}
	const files = (name) => async (page, sheet) => {
		await fromCard(page, name, 'Files')
		await sheet.getByRole('navigation', { name: 'Files' }).waitFor()
	}
	const step = (n) => async (page, sheet) => {
		await newPrototype(page, sheet)
		await sheet.getByText('Ask me questions first').tap()
		await still()
		await idea(sheet).fill('A leave tracker')
		for (let at = 0; at < n; at++) {
			await sheet.locator('.sheet-actions button:enabled:visible', { hasText: /^(Skip|Next|Done)$/ }).last().tap()
			await still()
		}
	}
	await look('01-rename', (page) => fromCard(page, setup.longTitle, 'Rename'))
	await look('02-delete-long-text', (page) => fromCard(page, setup.longTitle, 'Delete'))
	await look('03-files-many-items', files(setup.longTitle))
	await look('04-files-a-file', async (page, sheet) => {
		await files(tracker)(page, sheet)
		await press(sheet, /line\.ts/)
		await sheet.locator('pre.sketch-code').waitFor()
	})
	await look('05-files-long-text', async (page, sheet) => {
		await files(setup.longTitle)(page, sheet)
		await press(sheet, new RegExp(setup.longFile))
		await sheet.locator('pre.sketch-code').waitFor()
	})
	await look('06-files-first-use', (page) => fromCard(page, 'Nothing yet', 'Files'))
	await look('07-files-loading', (page) => fromCard(page, tracker, 'Files'), { before: never(/list_prototype_files/) })
	await look('08-files-error', (page) => fromCard(page, tracker, 'Files'), { before: fails(/list_prototype_files/) })
	await look('09-history-many-items', history)
	await look('10-history-no-results', async (page, sheet) => {
		await history(page, sheet)
		await sheet.getByLabel('Search prompts').fill('payroll')
	})
	await look('11-history-first-use', (page) => fromCard(page, 'Nothing yet', 'History'))
	await look('12-history-loading', (page) => fromCard(page, tracker, 'History'), { before: never(/api\.list_versions/) })
	await look('13-history-error', (page) => fromCard(page, tracker, 'History'), { before: fails(/api\.list_versions/) })
	await look('14-restore', async (page, sheet) => {
		await history(page, sheet)
		await fromVersion(page, sheet, 95, 'Restore this version')
		await sheet.locator('.sheet-actions button:enabled', { hasText: 'Restore' }).waitFor()
	})
	await look(
		'15-delete-versions',
		async (page, sheet) => {
			await history(page, sheet)
			await fromVersion(page, sheet, 95, 'Delete this and older versions')
			await sheet.getByRole('button', { name: /^Delete \d+ versions$/ }).waitFor()
		},
		{ before: nearlyFull },
	)
	await look('16-new-choose', newPrototype)
	await look('17-new-describe', async (page, sheet) => {
		await newPrototype(page, sheet)
		await sheet.getByText('Just describe it').tap()
	})
	await look('18-new-what', step(0))
	await look('19-new-who', step(1))
	await look('20-new-screens', step(2))
	await look('21-new-handle', step(3))
	await look('22-new-ready', step(4))
	await look('23-share-many-items', async (_page, sheet) => rowsOf(sheet), { start: sharing })
	await look('24-share-error', async (page, sheet) => {
		await rowsOf(sheet)
		await sheet.getByRole('combobox', { name: 'Invite people' }).fill('nobody-by-this-name')
		await press(sheet, 'Invite')
		await sheet.getByText(/No Sketch user/).waitFor()
	}, { start: sharing })
	await look('25-share-loading', async () => {}, { start: sharing, before: never(/share_info/) })
	await look('26-share-failed', (_page, sheet) => sheet.getByRole('button', { name: 'Try again' }).waitFor(), { start: sharing, before: fails(/share_info/) })
	await look('27-share-first-use', async (page, sheet) => {
		await fromCard(page, 'Nothing yet', 'Share…')
		await rowsOf(sheet)
	})
	await look('28-start-over', async (page) => {
		await page.goto(`${ORIGIN}/`, { waitUntil: 'load' })
		await page.getByRole('button', { name: 'Start over' }).tap()
	}, { start: (options) => open(setup.fresh, options) })
	await look('29-delete-variant', async (page) => onVariant(page, await canvas(page, 'set:home/spend-summary'), 'Totals', 'Delete variant'), {
		start: (options) => open(setup.sid, options),
	})
}

try {
	await draw('phone', PHONE, 'light')
	await draw('phone-dark', PHONE, 'dark')
	await draw('small', SMALL, 'light')

	// Rename and Delete, from a card.
	{
		const { context, page, sheet } = await gallery()
		await fromCard(page, 'Old name', 'Rename')
		answer.rename = { asked: await seen(page), typing: await typing(page) }
		await sheet.getByRole('textbox', { name: 'Name' }).fill('New name')
		await press(sheet, 'Rename')
		await cardOf(page, 'New name').waitFor()
		Object.assign(answer.rename, { after: await left(sheet), renamed: await cardOf(page, 'New name').count() })

		await fromCard(page, 'Throw away', 'Delete')
		answer.delete = { asked: await seen(page) }
		await press(sheet, 'Delete')
		await cardOf(page, 'Throw away').waitFor({ state: 'detached' })
		Object.assign(answer.delete, { after: await left(sheet), cards: await cardOf(page, 'Throw away').count() })
		await context.close()
	}

	// The first use's own question.
	{
		const { context, page, sheet } = await open(setup.fresh)
		await page.goto(`${ORIGIN}/`, { waitUntil: 'load' })
		await page.getByRole('button', { name: 'Start over' }).tap()
		answer.startOver = { asked: await seen(page) }
		await press(sheet, 'Start over')
		await page.getByText('Still building', { exact: true }).waitFor({ state: 'detached' })
		answer.startOver.after = await left(sheet)
		await context.close()
	}

	// Files: the list, a file, back, and on its side.
	{
		const { context, page, sheet } = await gallery()
		await fromCard(page, tracker, 'Files')
		const list = await seen(page)
		await press(sheet, /line\.ts/)
		await sheet.locator('pre.sketch-code').waitFor()
		answer.files = { list, file: await seen(page) }
		const code = page.locator('div:has(> pre.sketch-code)')
		const box = await code.boundingBox()
		await swipe(page, { x: box.x + box.width - 40, y: box.y + 40 }, { x: -200 })
		answer.files.sideways = await code.evaluate((one) => {
			const scroller = one.closest('[role="dialog"]').lastElementChild
			return { box: one.scrollWidth - one.clientWidth, read: one.scrollLeft, sheet: scroller.scrollWidth - scroller.clientWidth, moved: scroller.scrollLeft + scrollX }
		})
		answer.files.after = await goBack(sheet)
		answer.files.focus = await focus(page)
		await outside(page)
		answer.files.closed = await sheet.count()

		await fromCard(page, tracker, 'Files')
		await page.setViewportSize({ width: 844, height: 390 })
		await page.locator('pre.sketch-code').waitFor()
		const turned = await seen(page)
		answer.files.turned = { sheets: turned.sheets, source: turned.source, file: await page.locator('p.truncate[title^="src/"]:not(:has(*))').first().getAttribute('title') }
		await context.close()
	}

	// History, and the two pages inside it. The toast of a restore stands clear of the sheet's buttons.
	{
		const { context, page, sheet } = await gallery(setup.sid, { before: nearlyFull })
		await fromCard(page, tracker, 'History')
		await rowsOf(sheet)
		const count = () => sheet.getByText(/^\d+ versions$/).innerText()
		answer.history = { list: await seen(page), count: await count() }
		await versionRow(sheet, 50).scrollIntoViewIfNeeded()
		await still()
		const before = await scrollTop(page)
		await fromVersion(page, sheet, 50, 'Restore this version')
		const restore = sheet.locator('.sheet-actions button:enabled', { hasText: 'Restore' })
		await restore.waitFor()
		answer.history.restore = await seen(page)
		answer.history.back = await goBack(sheet)
		answer.history.scroll = [before, await scrollTop(page)]

		let go
		const held = new Promise((resolve) => (go = resolve))
		await fromVersion(page, sheet, 50, 'Restore this version')
		await restore.waitFor()
		await page.route(/api\.restore_version/, async (route) => {
			await held
			await route.continue()
		})
		await restore.tap()
		await sleep(200)
		const is = async () => ({ title: await title(sheet), dialogs: await sheet.count() })
		answer.history.busy = { backOff: await back(sheet).isDisabled() }
		await swipe(page, await middle(sheet), { y: 260 })
		answer.history.busy.swipe = await is()
		await outside(page)
		answer.history.busy.outside = await is()
		go()
		const restored = toast(page, 'Version restored')
		await restored.waitFor()
		await sleep(600)
		const top = async (one) => Math.round((await one.boundingBox()).y)
		answer.toast = { app: { top: await top(restored) } }
		Object.assign(answer.history, { restored: await title(sheet), recount: await count() })
		await shot(page, '30-toast-over-a-sheet-phone')
		await outside(page)
		answer.toast.stays = (await sheet.count()) === 0 && (await top(restored)) === answer.toast.app.top
		await restored.waitFor({ state: 'detached' })
		await cardOf(page, tracker).getByRole('button', { name: 'Prototype actions' }).tap()
		await page.getByRole('menuitem', { name: 'Refresh preview' }).tap()
		const next = page.locator('[data-sonner-toast]').first()
		await next.waitFor()
		await sleep(600)
		answer.toast.later = await top(next)

		await fromCard(page, tracker, 'History')
		await rowsOf(sheet)
		await versionRow(sheet, 50).scrollIntoViewIfNeeded()
		await fromVersion(page, sheet, 50, 'Delete this and older versions')
		const remove = sheet.getByRole('button', { name: /^Delete \d+ versions$/ })
		await remove.waitFor()
		answer.prune = { asked: await seen(page) }
		await remove.tap()
		await toast(page, /^Deleted \d+ versions/).waitFor()
		await still()
		answer.prune.after = await title(sheet)
		answer.prune.oldest = Number((await sheet.locator('li').last().innerText()).match(/v(\d+)/)[1])
		await swipe(page, await middle(sheet), { y: 300 })
		// Without a check service, Refresh preview's own toast says so, and stands where the tap goes.
		await page.locator('[data-sonner-toast]').first().waitFor({ state: 'detached' })
		if (await sheet.count()) await outside(page)
		answer.prune.closed = await sheet.count()
		await context.close()
	}

	// New prototype: every step in one page of the sheet.
	{
		const { context, page, sheet } = await gallery()
		await newPrototype(page, sheet)
		answer.new = { choose: await seen(page), top: [] }
		await sheet.getByText('Ask me questions first').tap()
		answer.new.what = await seen(page)
		answer.new.top.push(await scrollTop(page))
		await idea(sheet).fill('A leave tracker')
		await press(sheet, 'Next')
		answer.new.who = await seen(page)
		answer.new.top.push(await scrollTop(page))
		await goBack(sheet)
		answer.new.typed = await idea(sheet).inputValue()
		await press(sheet, 'Next')
		await still()
		await press(sheet, 'Skip')
		await still()
		await sheet.locator('[role="dialog"] > :last-child, .overflow-y-auto').first().evaluate(() => {
			const scroller = document.querySelector('[role="dialog"]').lastElementChild
			scroller.scrollTop = scroller.scrollHeight
		}).catch(() => {})
		await press(sheet, 'Skip')
		await still()
		answer.new.top.push(await scrollTop(page))
		await press(sheet, 'Done')
		answer.new.ready = await seen(page)
		answer.new.top.push(await scrollTop(page))
		await press(sheet, 'Copy prompt')
		answer.new.copied = (await sheet.getByRole('button', { name: 'Copied' }).innerText()).trim()
		answer.new.closed = (await outside(page), await sheet.count())
		await newPrototype(page, sheet)
		answer.new.start = await back(sheet).count()
		await context.close()
	}

	// The keyboard comes up under a step.
	answer.keyboard = {}
	for (const [size, viewport, tall] of [['390', { width: 390, height: 700 }, 300], ['320', SMALL, 253]]) {
		const before = (page) =>
			page.addInitScript(() => {
				window.__keyboard = 0
				const view = window.visualViewport
				Object.defineProperty(view, 'height', { get: () => innerHeight - window.__keyboard })
				window.__type = (much) => ((window.__keyboard = much), view.dispatchEvent(new Event('resize')))
			})
		const { context, page, sheet } = await gallery(setup.sid, { viewport, before })
		await newPrototype(page, sheet)
		await sheet.getByText('Ask me questions first').tap()
		await still()
		await idea(sheet).fill('A leave tracker for a team of forty')
		await idea(sheet).focus()
		await page.evaluate((much) => window.__type(much), tall)
		await sleep(300)
		answer.keyboard[size] = await page.evaluate((much) => {
			const box = (one) => one.getBoundingClientRect()
			const sheet = document.querySelector('[role="dialog"]')
			const buttons = [...sheet.querySelectorAll('.sheet-actions')].find((one) => box(one).height)
			const main = [...buttons.querySelectorAll('button')].find((one) => one.innerText.trim() === 'Next')
			const field = box(document.activeElement)
			return { main: box(main).bottom, room: innerHeight - much, field: Math.min(field.bottom, box(buttons).top) - Math.max(field.top, box(sheet.querySelector('h2')).bottom) }
		}, tall)
		await shot(page, `31-keyboard-${size}`)
		await context.close()
	}

	// The canvas's two questions.
	{
		const { context, page, sheet } = await open()
		const frame = await canvas(page, 'set:home/spend-summary')
		await onVariant(page, frame, 'Totals', 'Delete variant')
		answer.variant = { asked: await seen(page) }
		await press(sheet, 'Cancel')
		await still()
		answer.variant.cancelled = await sheet.count()
		await onVariant(page, frame, 'Bars', 'Keep only this')
		answer.variant.keep = await seen(page)
		await press(sheet, 'Keep only this')
		await toast(page, 'Kept Bars').waitFor()
		Object.assign(answer.variant, { after: await left(sheet), said: await page.locator('[data-sonner-toast]', { hasText: 'Kept Bars' }).count() })
		await context.close()
	}

	// Delete resolved, from the comments sheet.
	{
		const { context, page } = await open()
		await canvas(page, '')
		await page.keyboard.press('c')
		await sleep(600)
		await page.locator('[data-annotate-bar] button:has(.lucide-panel-right)').tap()
		await page.getByRole('button', { name: 'Comment options' }).tap()
		await page.locator('[role="menuitem"]', { hasText: 'Delete resolved' }).tap()
		answer.resolved = { asked: await seen(page) }
		await shot(page, '32-delete-resolved-phone')
		await page.locator('.sheet-actions button', { hasText: 'Delete' }).tap()
		await page.locator('[data-sheet-pages]').waitFor({ state: 'detached' })
		answer.resolved.after = await page.locator('[data-sheet-pages]').count()
		await context.close()
	}

	// Share, on the owner's own Page.
	{
		const { context, page, sheet } = await ownPage()
		await page.keyboard.press('c') // the annotate bar is up, and the sheet stands over it
		await page.locator('[data-annotate-bar]').waitFor()
		await shareOn(page).tap()
		await rowsOf(sheet)
		answer.share = { asked: await seen(page), typing: await typing(page), people: await sheet.locator('li').count() }
		answer.share.room = await sheet.evaluate((one) => one.lastElementChild.scrollHeight - one.lastElementChild.clientHeight)
		await sheet.getByRole('combobox', { name: 'Invite people' }).fill('d2t-newest@example.com')
		await press(sheet, 'Invite')
		const row = sheet.locator('li', { hasText: 'd2t-newest@example.com' })
		await row.waitFor()
		const invited = toast(page, 'Invited. Send them the link')
		await invited.waitFor()
		await sleep(600)
		answer.toast.shell = { top: Math.round((await invited.boundingBox()).y) }
		await shot(page, '33-share-invited-phone')
		await row.getByRole('button').tap()
		await page.getByRole('menuitem', { name: 'Remove' }).waitFor()
		answer.share.menuInShell = await page.getByRole('menu').evaluate((one) => Boolean(one.closest('[data-annotate-menus]')))
		await page.getByRole('menuitem', { name: 'Remove' }).tap()
		await row.waitFor({ state: 'detached' })

		await sheet.getByRole('combobox', { name: /Who can open it/ }).tap()
		await shot(page, '34-share-access-phone')
		const saved = page.waitForResponse((r) => r.url().includes('set_access') && r.ok())
		await page.getByRole('option', { name: 'Public' }).tap()
		await saved
		await still()
		answer.share.access = (await sheet.getByRole('combobox', { name: /Who can open it/ }).innerText()).trim()
		await press(sheet, 'Copy link')
		await sleep(300)
		answer.share.copied = (await page.evaluate(() => navigator.clipboard.readText())).includes(setup.page)
		const { y } = await sheet.boundingBox()
		await swipe(page, { x: 195, y: y + 14 }, { y: 400 })
		answer.share.closed = await left(sheet)
		await context.close()
	}
	// The session ended: said on a page of the sheet, and there is no way past it.
	{
		const { context, page, sheet } = await ownPage()
		await sleep(1000)
		await context.clearCookies()
		await shareOn(page).tap()
		await sheet.getByRole('button', { name: 'Sign in' }).waitFor()
		answer.signedOut = { asked: await seen(page) }
		await outside(page)
		await swipe(page, await middle(sheet), { y: 260 })
		answer.signedOut.after = await seen(page)
		await shot(page, '35-signed-out-phone')
		await page.route('**/login', (route) => route.fulfill({ body: 'login' }))
		await press(sheet, 'Sign in')
		await page.waitForURL('**/login')
		answer.signedOut.left = new URL(page.url()).pathname
		await context.close()
	}

	// A narrow window on a computer, in both browsers. WebKit has no resolver rules, and finds a *.localhost by itself.
	answer.mouse = { chromium: await withMouse(browser) }
	if (existsSync(webkit.executablePath())) {
		const other = await webkit.launch()
		answer.mouse.webkit = await withMouse(other).finally(() => other.close())
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	answer.failedAt = current ? current.url() : ''
	await current?.screenshot({ path: `${shots}/failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
