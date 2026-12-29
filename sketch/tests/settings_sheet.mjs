// Settings on a phone, in a real browser with touch. `test_settings_sheet.py` makes the people, reads the JSON this
// prints on stdout and makes the assertions.
//
//   node settings_sheet.mjs <playwright entry> <setup, as JSON>
//
// A finger is Chrome's own touch input, so a swipe scrolls or drags as it would on a phone. Only the keyboard is acted:
// no desktop browser has one that covers the page, so `visualViewport` is told that it does.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const setup = JSON.parse(setupJson)
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const { host, port, sids, shots } = setup
const ORIGIN = `http://${host}:${port}`
const PHONE = { width: 390, height: 844 }
const SMALL = { width: 320, height: 568 }
const answer = { errors: [], fits: {}, closed: {} }
let current = null
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(sid, { viewport = PHONE, colorScheme = 'light', touch = true } = {}) {
	const context = await browser.newContext({ viewport, colorScheme, deviceScaleFactor: 2, hasTouch: touch, isMobile: touch })
	context.setDefaultTimeout(30000)
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	await context.addInitScript((scheme) => localStorage.setItem('theme', scheme), colorScheme)
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	return { context, page, sheet: page.getByRole('dialog') }
}

// A page slides in, and a sheet slides away.
const still = () => sleep(450)
const shot = async (page, name) => {
	await still()
	if (shots) await page.screenshot({ path: `${shots}/${name}.png` })
}
const title = async (sheet) => (await sheet.getByRole('heading', { level: 2 }).first().innerText()).trim()
const back = (sheet) => sheet.getByRole('button', { name: 'Back', exact: true })
const goBack = async (sheet) => {
	await back(sheet).tap()
	await still()
	return title(sheet)
}
const focus = (page) => page.evaluate(() => document.activeElement.getAttribute('aria-label') || document.activeElement.innerText.trim())
const scrollTop = (page) => page.evaluate(() => Math.round(document.querySelector('[role="dialog"]').lastElementChild.scrollTop))
const settings = async (page, tab = '') => {
	await page.goto(`${ORIGIN}/settings${tab && `?tab=${tab}`}`, { waitUntil: 'load' })
	await page.getByRole('dialog').waitFor()
	await still()
}
const members = (sheet) => sheet.getByRole('heading', { name: /^Members/ }).waitFor()
const shownButtons = (sheet) =>
	sheet.locator('[data-slot="actions"] button').evaluateAll((all) =>
		all
			.map((one) => ({ box: one.getBoundingClientRect(), label: one.innerText.trim() }))
			.filter(({ box }) => box.width)
			.sort((a, b) => a.box.top - b.box.top)
			.map(({ box, label }) => ({ label, width: box.width, height: box.height })),
	)

/** One finger from a point, down (or up) by so much, and off. */
async function swipe(page, from, by) {
	const cdp = await page.context().newCDPSession(page)
	const at = (y) => [{ x: from.x, y }]
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(from.y) })
	for (let step = 1; step <= 12; step++) {
		await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(from.y + (by * step) / 12) })
		await sleep(16)
	}
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
	await sleep(700)
}
const middle = async (sheet) => {
	const box = await sheet.boundingBox()
	return { x: box.x + box.width / 2, y: box.y + Math.min(box.height / 2, 200) }
}

/** Whether the page on screen is inside the sheet, with nothing to push sideways. */
const fits = (page) =>
	page.evaluate(() => {
		const sheet = document.querySelector('[role="dialog"]')
		const room = sheet.getBoundingClientRect()
		const out = [...sheet.querySelectorAll('button, input, textarea, li, h2, p')]
			.filter((one) => !one.closest('.sr-only'))
			.map((one) => ({ box: one.getBoundingClientRect(), what: one.innerText.slice(0, 40) }))
			.filter(({ box }) => box.width && (box.left < room.left - 0.5 || box.right > room.right + 0.5))
			.map(({ what }) => what)
		// The last thing to press. The room under it is for the finger; a page that scrolls has it at its end.
		const scroller = sheet.lastElementChild
		scroller.scrollTop = scroller.scrollHeight
		const last = Math.max(...[...sheet.querySelectorAll('button, input, textarea')].map((one) => one.getBoundingClientRect()).filter((box) => box.width).map((box) => box.bottom))
		scroller.scrollTop = 0
		const sideways = [...sheet.querySelectorAll('*'), document.documentElement].some(
			(one) => one.scrollWidth > one.clientWidth + 1 && ['auto', 'scroll'].includes(getComputedStyle(one).overflowX),
		)
		return { sideways, out, tall: room.height <= innerHeight * 0.901, short: room.height < innerHeight * 0.499, under: Math.round(room.bottom - last) }
	})

/** Every page and state once more, for looking at. */
async function draw(suffix, viewport, colorScheme) {
	const look = async (sid, tab, name, act = async () => {}, before = async () => {}) => {
		const { context, page, sheet } = await open(sid, { viewport, colorScheme })
		await before(page)
		await settings(page, tab)
		await act(page, sheet)
		await shot(page, `${name}-${suffix}`)
		answer.fits[`${name}-${suffix}`] = await fits(page)
		await context.close()
	}
	const invite = async (page, sheet) => {
		await members(sheet)
		await sheet.getByRole('button', { name: 'Invite', exact: true }).tap()
		await page.getByLabel('Work emails').waitFor()
	}
	const remove = (name) => async (page, sheet) => {
		await members(sheet)
		await sheet.getByRole('button', { name: `Actions for ${name}` }).tap()
		await page.getByRole('menuitem', { name: `Remove ${name}` }).tap()
		await sheet.locator('button:enabled', { hasText: /^Remove$/ }).waitFor()
	}
	await look(sids.admin, '', 'sheet-01-list')
	await look(sids.admin, 'profile', 'sheet-02-profile')
	await look(sids.admin, 'appearance', 'sheet-03-appearance')
	await look(sids.admin, 'agents', 'sheet-04-agents-first-use', (page, sheet) => sheet.getByText('Token').first().waitFor())
	await look(sids.admin, 'organisation', 'sheet-05-organisation-many-items', (_page, sheet) => members(sheet))
	await look(sids.none, 'organisation', 'sheet-06-organisation-first-use', (_page, sheet) => sheet.getByLabel('Work email').waitFor())
	await look(sids.longest, 'organisation', 'sheet-07-organisation-long-text', (_page, sheet) => members(sheet))
	await look(sids.admin, 'organisation', 'sheet-08-invite', invite)
	await look(sids.admin, 'organisation', 'sheet-09-invite-error', async (page, sheet) => {
		await invite(page, sheet)
		await page.getByLabel('Work emails').fill('tara@gmail.com')
		await sheet.getByRole('button', { name: 'Send invite' }).tap()
	})
	await look(sids.admin, 'organisation', 'sheet-10-remove', remove('Person 003'))
	await look(sids.longest, 'organisation', 'sheet-11-remove-long-text', remove('Bartholomew Christopher Montgomery-Cholmondeley the Younger'))
	await look(sids.admin, 'agents', 'sheet-12-regenerate', (page, sheet) => sheet.getByRole('button', { name: 'Regenerate' }).tap())
	await look(sids.admin, 'profile', 'sheet-13-delete-account', async (page, sheet) => {
		await sheet.getByRole('button', { name: 'Delete account' }).tap()
		await sheet.getByLabel('Type your username').waitFor()
	})
	await look(sids.admin, 'organisation', 'sheet-14-loading', async () => {}, (page) => page.route(/people\.overview/, () => {}))
	await look(
		sids.admin,
		'organisation',
		'sheet-15-error',
		(_page, sheet) => sheet.getByRole('button', { name: 'Try again' }).waitFor(),
		(page) => page.route(/people\.overview/, (route) => route.abort()),
	)
	await look(sids.admin, 'organisation', 'sheet-16-member-menu', async (page, sheet) => {
		await members(sheet)
		await sheet.getByRole('button', { name: 'Actions for Person 003' }).tap()
		await page.getByRole('menuitem').first().waitFor()
	})
}

try {
	await draw('phone', PHONE, 'light')
	await draw('phone-dark', PHONE, 'dark')
	await draw('small', SMALL, 'light')

	// From the gear: the list, a section, back, and the three ways to close it.
	{
		const { context, page, sheet } = await open(sids.admin)
		await page.goto(`${ORIGIN}/`)
		const gear = page.getByRole('button', { name: 'Settings', exact: true })
		await gear.tap()
		await still()
		const rows = sheet.getByRole('navigation').getByRole('button')
		answer.list = {
			title: await title(sheet),
			back: await back(sheet).count(),
			rows: (await rows.allInnerTexts()).map((one) => one.split('\n').map((s) => s.trim()).filter((s) => s.length > 1).join(' ')),
			groups: await sheet.getByRole('heading', { level: 3 }).allInnerTexts(),
			shortest: Math.min(...(await rows.evaluateAll((all) => all.map((one) => one.offsetHeight)))),
		}
		await rows.filter({ hasText: 'Profile' }).tap()
		await still()
		const box = await back(sheet).boundingBox()
		answer.section = { title: await title(sheet), back: await back(sheet).count(), dialogs: await sheet.count(), target: [box.width, box.height] }
		answer.section.after = await goBack(sheet)
		answer.section.focus = (await focus(page)).split('\n').pop().trim()

		await page.touchscreen.tap(195, 40)
		await still()
		answer.closed.outside = await sheet.count()
		await gear.tap()
		await still()
		await swipe(page, await middle(sheet), 260)
		answer.closed.swipe = await sheet.count()
		await gear.tap()
		await still()
		await rows.filter({ hasText: 'Appearance' }).tap()
		await still()
		await page.keyboard.press('Escape')
		await still()
		answer.closed.escape = await sheet.count()
		await context.close()
	}

	// A link to a section, and what closing leaves behind.
	{
		const { context, page, sheet } = await open(sids.admin)
		await settings(page, 'agents')
		answer.link = { title: await title(sheet), after: await goBack(sheet) }
		await page.touchscreen.tap(195, 40)
		await still()
		answer.link.path = await page.evaluate(() => location.pathname + location.search)
		await settings(page)
		answer.link.plain = await title(sheet)
		await context.close()
	}

	// Settings, Organisation, Invite: three pages, one sheet. Then a member far down the list.
	{
		const { context, page, sheet } = await open(sids.admin)
		await settings(page, 'organisation')
		await members(sheet)
		await sheet.getByRole('button', { name: 'Invite', exact: true }).tap()
		await still()
		const buttons = await shownButtons(sheet)
		const room = (await sheet.boundingBox()).width
		answer.invite = {
			titles: [await title(sheet)],
			dialogs: await sheet.count(),
			typing: await page.evaluate(() => document.activeElement.tagName === 'TEXTAREA'),
			buttons: buttons.map((one) => one.label),
			wide: buttons.every((one) => one.width === room - 40),
			tall: buttons.every((one) => one.height >= 44),
		}
		answer.invite.titles.push(await goBack(sheet), await goBack(sheet))

		await sheet.getByRole('button', { name: /Organisation/ }).tap()
		await members(sheet)
		const actions = sheet.getByRole('button', { name: `Actions for ${setup.farDown}` })
		const ask = async () => {
			await actions.scrollIntoViewIfNeeded()
			await still()
			const before = await scrollTop(page)
			await actions.tap()
			await page.getByRole('menuitem', { name: `Remove ${setup.farDown}` }).tap()
			await sheet.locator('button:enabled', { hasText: /^Remove$/ }).waitFor()
			await still()
			return before
		}
		answer.remove = { before: await ask(), title: await title(sheet), dialogs: await sheet.count(), menus: await page.getByRole('menu').count() }
		await goBack(sheet)
		Object.assign(answer.remove, { back: await scrollTop(page), focus: await focus(page) })

		// The answer is held back, and nothing gets the page out of the way meanwhile.
		let go
		const held = new Promise((resolve) => (go = resolve))
		await page.route(/people\.remove_member/, async (route) => {
			await held
			await route.continue()
		})
		await ask()
		await sheet.locator('button:enabled', { hasText: /^Remove$/ }).tap()
		await sleep(200)
		const rest = (await sheet.boundingBox()).y
		const seen = async () => ({ title: await title(sheet), dialogs: await sheet.count(), moved: Math.round((await sheet.boundingBox()).y - rest) })
		answer.busy = { backOff: await back(sheet).isDisabled() }
		await swipe(page, await middle(sheet), 260)
		answer.busy.swipe = await seen()
		await page.touchscreen.tap(195, 40)
		await sleep(300)
		answer.busy.outside = await seen()
		await page.keyboard.press('Escape')
		await sleep(300)
		answer.busy.escape = await seen()
		go()
		const toast = page.locator('[data-sonner-toast]')
		await toast.filter({ hasText: `Removed ${setup.farDown}` }).waitFor()
		await sleep(800)
		Object.assign(answer.busy, { after: await title(sheet), scroll: await scrollTop(page), gone: await actions.count() })

		await toast.getByRole('button').first().tap()
		await sleep(700)
		answer.toast = { title: await title(sheet), toasts: await toast.count() }

		const before = await scrollTop(page)
		await swipe(page, await middle(sheet), 260)
		answer.scrolled = { before, after: await scrollTop(page), title: await title(sheet) }
		await context.close()
	}

	// The keyboard comes up under the Invite page.
	{
		const { context, page, sheet } = await open(sids.admin, { viewport: { width: 390, height: 700 } })
		await page.addInitScript(() => {
			window.__keyboard = 0
			const view = window.visualViewport
			Object.defineProperty(view, 'height', { get: () => innerHeight - window.__keyboard })
			window.__type = (tall) => ((window.__keyboard = tall), view.dispatchEvent(new Event('resize')))
		})
		await settings(page, 'organisation')
		await members(sheet)
		await sheet.getByRole('button', { name: 'Invite', exact: true }).tap()
		await still()
		await page.evaluate(() => window.__type(300))
		await sleep(300)
		answer.keyboard = await page.evaluate(() => {
			const box = (one) => one.getBoundingClientRect()
			const sheet = document.querySelector('[role="dialog"]')
			const [field, title] = [box(document.activeElement), box(sheet.querySelector('h2'))]
			const buttons = [...sheet.querySelectorAll('.sheet-actions')].map(box).find((one) => one.height)
			return { bottom: box(sheet).bottom, top: box(sheet).top, room: innerHeight - 300, field: field.top >= title.bottom && field.bottom <= buttons.top + 1 }
		})
		await shot(page, 'sheet-17-keyboard-phone')
		await page.evaluate(() => window.__type(0))
		answer.keyboard.after = await page.evaluate(() => document.querySelector('[role="dialog"]').style.bottom)
		await context.close()
	}

	// On its side, and back.
	{
		const { context, page, sheet } = await open(sids.admin)
		await settings(page, 'organisation')
		await members(sheet)
		await sheet.getByRole('button', { name: 'Invite', exact: true }).tap()
		const field = page.getByLabel('Work emails')
		await field.fill('tara')
		await page.setViewportSize({ width: 844, height: 390 })
		await still()
		answer.turned = { wide: await field.inputValue(), sheets: await page.locator('[data-sheet-pages]').count() }
		await shot(page, 'sheet-18-on-its-side-phone')
		await page.setViewportSize(PHONE)
		await still()
		Object.assign(answer.turned, { narrow: await field.inputValue(), title: await title(sheet), dialogs: await sheet.count() })
		await goBack(sheet)
		await goBack(sheet)
		await sheet.getByRole('button', { name: /Profile/ }).tap()
		await page.getByLabel('Name', { exact: true }).fill('Milo H')
		await page.setViewportSize({ width: 844, height: 390 })
		await still()
		await page.setViewportSize(PHONE)
		await still()
		Object.assign(answer.turned, { name: await page.getByLabel('Name', { exact: true }).inputValue(), nameTitle: await title(sheet) })

		await sheet.getByRole('button', { name: 'Delete account' }).tap()
		await still()
		answer.delete = { title: await title(sheet), dialogs: await sheet.count() }
		await context.close()
	}

	// Asked from code.
	{
		const { context, page, sheet } = await open(sids.admin)
		await settings(page, 'agents')
		const regenerate = () => sheet.getByRole('button', { name: 'Regenerate' }).last()
		await regenerate().tap()
		await still()
		answer.questions = { title: await title(sheet), dialogs: await sheet.count(), buttons: (await shownButtons(sheet)).map((one) => one.label) }
		await sheet.getByRole('button', { name: 'Cancel' }).tap()
		await still()
		answer.questions.cancelled = await title(sheet)
		await regenerate().tap()
		await still()
		await regenerate().tap()
		await page.getByText('Token regenerated').waitFor()
		await still()
		answer.questions.done = await title(sheet)
		await settings(page, 'organisation')
		await members(sheet)
		await sheet.getByRole('button', { name: 'Actions for Milo Hart' }).tap()
		await page.getByRole('menuitem', { name: 'Stop being admin' }).tap()
		await still()
		answer.questions.stepDown = await title(sheet)
		await context.close()
	}

	// One pixel wider than a phone.
	{
		const { context, page } = await open(sids.admin, { viewport: { width: 640, height: 800 }, touch: false })
		await page.goto(`${ORIGIN}/settings?tab=organisation`)
		await page.getByRole('button', { name: 'Invite', exact: true }).click()
		await page.getByLabel('Work emails').waitFor()
		answer.wide = {
			sheets: await page.locator('[data-sheet-pages]').count(),
			tabs: await page.locator('[role="tab"]').count(),
			stacked: await page.locator('.dialog-content').count(),
		}
		await context.close()
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	answer.failedAt = current ? current.url() : ''
	await current?.screenshot({ path: `${shots || '.'}/failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
