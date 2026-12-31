// The app and the Viewer under a thumb, in a real browser with touch. `test_phone_screens.py` makes the people and the
// prototypes, reads the JSON this prints on stdout and makes the assertions.
//
//   node phone_screens.mjs <playwright entry> <setup, as JSON>
//
// The keyboard is acted: `visualViewport` is told that one covers the page.
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const setup = JSON.parse(setupJson)
const { chromium, webkit } = await import(pathToFileURL(playwrightEntry).href)

const { host, port, shots } = setup
const ORIGIN = `http://${host}:${port}`
const PHONE = { width: 390, height: 844 }
const answer = { errors: [], screens: {}, notes: {} }
let current = null
let other = null
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const still = () => sleep(500)
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function person(sid, viewport = PHONE, on = browser) {
	const touch = viewport.width < 1000
	const context = await on.newContext({ viewport, deviceScaleFactor: 2, hasTouch: touch, isMobile: touch })
	context.setDefaultTimeout(20000)
	if (sid) await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	await context.addInitScript(() => {
		window.__keyboard = 0
		const view = window.visualViewport
		Object.defineProperty(view, 'height', { get: () => innerHeight - window.__keyboard })
		window.__type = (much) => ((window.__keyboard = much), view.dispatchEvent(new Event('resize')))
	})
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	return page
}
async function go(page, path, ready) {
	await page.goto(ORIGIN + path, { waitUntil: 'load' })
	await ready.first().waitFor()
	await sleep(900)
}
const shot = (page, name) => page.screenshot({ path: `${shots}/${name}.png` })

/** What is wrong for a thumb on this screen. The press area is found by hit testing, so what a button takes from around it
 * counts, and what a neighbour takes from it does too. */
const thumb = (page) =>
	page.evaluate(() => {
		const out = { sideways: document.documentElement.scrollWidth > innerWidth, short: [], taken: [], zooms: [] }
		const name = (e) => (e.ariaLabel || e.innerText || e.placeholder || e.tagName).trim().split('\n')[0]
		const pressed = (x, y) => document.elementFromPoint(x, y)?.closest('button, a, label')
		for (const e of document.querySelectorAll('button, input, textarea, [role=radio], [role=menuitem]')) {
			const r = e.getBoundingClientRect()
			const [x, y] = [r.x + r.width / 2, r.y + r.height / 2]
			if (!r.width || !r.height || x < 0 || x > innerWidth || y < 0 || y > innerHeight) continue
			const hits = (px, py) => e.contains(document.elementFromPoint(px, py))
			if (!hits(x, y)) continue
			if (/^(INPUT|TEXTAREA)$/.test(e.tagName)) {
				if (!/checkbox|radio|file/.test(e.type) && parseFloat(getComputedStyle(e).fontSize) < 16) out.zooms.push(name(e))
				continue
			}
			let tall = 1
			for (const step of [-1, 1]) for (let n = 1; n < 60 && hits(x, y + step * n); n++) tall++
			if (tall < 40) out.short.push(`${name(e)} ${tall}`)
			for (const px of [Math.max(1, r.left + 3), Math.min(innerWidth - 1, r.right - 3)]) {
				const other = pressed(px, y)
				if (other && other !== e && !e.contains(other) && !other.contains(e)) out.taken.push(`${name(e)} by ${name(other)}`)
			}
		}
		return out
	})

const note = (page) => page.locator('[data-laptop-note]')
const noted = async (page) => ((await note(page).count()) ? (await note(page).innerText()).trim() : '')
const button = (page, name) => page.getByRole('button', { name, exact: true })
const bar = (page) => page.locator('[data-annotate-bar]')
const tool = (page, name) => bar(page).getByRole('radio', { name: new RegExp(`^${name}`) })
const dock = (page) => page.locator('[data-docked]')
/** The box at the bottom, against the spot in the page it is about. */
const docked = async (page, spot) => {
	await still()
	const box = await dock(page).boundingBox()
	return {
		left: box.x,
		width: box.width,
		bottom: Math.round(box.y + box.height),
		clear: Math.round(box.y - (await spot.boundingBox()).y) > 10,
		bar: await bar(page).isVisible(),
		pill: await page.locator('[data-pill]').isVisible(),
	}
}

try {
	// Every screen of the app, on two widths.
	const page = await person(setup.sid)
	const guest = await person('')
	for (const width of [390, 360]) {
		for (const p of [page, guest]) await p.setViewportSize({ width, height: 844 })
		const search = page.getByRole('textbox')
		for (const [name, on, path, ready] of [
			['mine', page, '/', search],
			['feed', page, '/feed', page.getByRole('heading', { level: 2 }).or(search)],
			['changelog', page, '/changelog', page.getByRole('heading', { name: 'Changelog' })],
			['signedOut', guest, '/feed', button(guest, 'Sign in')],
			['login', guest, '/login', guest.getByRole('textbox')],
		]) {
			await go(on, path, ready)
			answer.screens[`${name}-${width}`] = await thumb(on)
			await shot(on, `${name}-${width}`)
		}
	}

	// The last tab of a row too wide for the phone.
	await go(page, '/changelog', page.getByRole('heading', { name: 'Changelog' }))
	const last = page.locator('.tabs-row [role="radio"]').last()
	answer.tabs = { before: (await last.boundingBox()).x + (await last.boundingBox()).width > 360 }
	await last.scrollIntoViewIfNeeded()
	answer.tabs.after = (await last.boundingBox()).x + (await last.boundingBox()).width <= 360
	await page.setViewportSize(PHONE)

	// "Easier on a laptop": in New prototype, until it is closed.
	const describe = async (p) => {
		await go(p, '/', p.getByRole('textbox'))
		await button(p, 'New prototype').first().click()
		await p.getByRole('dialog').getByText('Just describe it').click()
		await still()
	}
	await describe(page)
	answer.notes.agent = await noted(page)
	await shot(page, 'note-agent')
	await note(page).getByRole('button', { name: 'Close' }).tap()
	await still()
	answer.notes.closed = await noted(page)
	await describe(page)
	answer.notes.later = await noted(page)
	const desk = await person(setup.sid, { width: 1440, height: 900 })
	await describe(desk)
	answer.notes.desk = await noted(desk)

	// A design that is wider than the phone says so, and one that fits says nothing.
	const annotate = (p) => button(p, 'Annotate')
	await go(page, setup.wide, annotate(page))
	answer.notes.wide = await noted(page)
	await shot(page, 'note-wide')
	await go(desk, setup.wide, annotate(desk))
	answer.notes.wideOnADesk = await noted(desk)
	// A page in a desktop frame that is no wider than the phone, and one whose desktop frame is hidden there. On a Safari
	// before 17.4 as well, which has no `checkVisibility`.
	const older = await person(setup.sid)
	await older.addInitScript(() => delete Element.prototype.checkVisibility)
	for (const [when, on] of [['now', page], ['older', older]])
		for (const kind of ['framed', 'hidden']) {
			await go(on, setup[kind], annotate(on))
			answer.notes[`${kind}-${when}`] = await noted(on)
		}
	await older.context().close()
	await go(page, setup.path, annotate(page))
	answer.notes.fits = await noted(page)

	// The pill and the bar.
	const frame = page.frameLocator('iframe').first()
	const low = frame.getByText('Approve leave')
	await annotate(page).tap()
	await still()
	answer.screens.bar = await thumb(page)
	await shot(page, 'bar')

	// A comment on something low on the page: the box is at the bottom, and what it is about moves up over it.
	await tool(page, 'Comment').tap()
	await still()
	const at = await low.boundingBox()
	await page.touchscreen.tap(at.x + 20, at.y + at.height / 2)
	await dock(page).waitFor()
	answer.comment = { box: await docked(page, low) }
	answer.screens.comment = await thumb(page)
	await shot(page, 'comment')
	const words = dock(page).getByRole('textbox')
	await words.fill('Should this say who is told?')
	await page.evaluate(() => window.__type(300))
	answer.comment.typing = await docked(page, low)
	await shot(page, 'comment-keyboard')
	await dock(page).getByRole('button', { name: 'Comment', exact: true }).tap()
	await page.evaluate(() => window.__type(0))
	await dock(page).getByText('Should this say who is told?').waitFor()
	answer.comment.sent = await docked(page, low)
	await shot(page, 'thread')
	await dock(page).getByRole('button', { name: 'Close' }).tap()
	await still()
	answer.comment.closed = { docks: await dock(page).count(), bar: await bar(page).isVisible(), back: Math.round((await low.boundingBox()).y - at.y) }

	// The list of comments has the bottom of the screen to itself, and a row goes to its thread.
	await button(page, 'Show comments').tap()
	const sheet = page.getByRole('dialog').filter({ has: page.getByRole('heading', { level: 2 }) })
	await sheet.waitFor()
	await still()
	answer.list = { bar: await bar(page).isVisible() }
	answer.screens.list = await thumb(page)
	await shot(page, 'comments')
	await sheet.getByText('Should this say who is told?').tap()
	await dock(page).waitFor()
	await still()
	answer.list.after = { sheets: await sheet.count(), docks: await dock(page).count() }
	await dock(page).getByRole('button', { name: 'Close' }).tap()
	await still()

	// Notes: written at the bottom, listed in a sheet, edited and deleted there without a hover.
	await tool(page, 'Note').tap()
	await still()
	await page.touchscreen.tap(at.x + 20, at.y + at.height / 2)
	await dock(page).waitFor()
	answer.note = { box: await docked(page, low) }
	answer.screens.note = await thumb(page)
	await shot(page, 'note')
	await dock(page).getByRole('textbox').fill('Say who is told')
	await dock(page).getByRole('textbox').press('Enter')
	await dock(page).waitFor({ state: 'detached' })
	await page.locator('[data-notes-trigger] button').tap()
	await sheet.waitFor()
	await still()
	answer.note.sheet = {
		title: (await sheet.getByRole('heading', { level: 2 }).innerText()).trim(),
		edit: await button(sheet, 'Edit note').isVisible(),
		remove: await button(sheet, 'Delete note').isVisible(),
		bar: await bar(page).isVisible(),
	}
	answer.screens.notes = await thumb(page)
	await shot(page, 'notes')
	await button(sheet, 'Edit note').tap()
	await dock(page).waitFor()
	await still()
	answer.note.editing = { sheets: await sheet.count(), words: await dock(page).getByRole('textbox').inputValue() }
	await dock(page).getByRole('button', { name: 'Cancel' }).tap()
	await still()
	await page.locator('[data-notes-trigger] button').tap()
	await button(sheet, 'Delete note').tap()
	await still()
	answer.note.left = await page.locator('[data-notes-trigger]').count()
	await page.keyboard.press('Escape')
	await still()

	// Tweak: its panel at the bottom, with a way out of it.
	await go(page, setup.path, annotate(page))
	if (!(await bar(page).count())) await annotate(page).tap()
	await tool(page, 'Tweak').tap()
	await still()
	answer.notes.tweak = await noted(page)
	await shot(page, 'tweak-note')
	await note(page).getByRole('button', { name: 'Close' }).tap()
	await still()
	await page.touchscreen.tap(at.x + 20, at.y + at.height / 2)
	await dock(page).waitFor()
	answer.tweak = { box: await docked(page, low) }
	answer.screens.tweak = await thumb(page)
	await shot(page, 'tweak')
	await dock(page).getByRole('button', { name: 'Close' }).tap()
	await still()
	answer.tweak.closed = { docks: await dock(page).count(), bar: await bar(page).isVisible() }

	// Safari sends no click for a tap on something the page itself does nothing with: a tool takes the tap all the same.
	if (existsSync(webkit.executablePath())) {
		other = await webkit.launch()
		const safari = await person(setup.sid, PHONE, other)
		await go(safari, setup.path, button(safari, 'Annotate'))
		await button(safari, 'Annotate').tap()
		answer.webkit = {}
		for (const name of ['Comment', 'Tweak', 'Note']) {
			await tool(safari, name).tap()
			await still()
			await note(safari).getByRole('button', { name: 'Close' }).tap({ timeout: 1000 }).catch(() => {})
			await still()
			await safari.touchscreen.tap(at.x + 200, at.y + at.height / 2)
			await still()
			answer.webkit[name] = await dock(safari).count()
			await shot(safari, `webkit-${name}`)
			await dock(safari).getByRole('button', { name: /^(Close|Cancel)$/ }).tap()
			await still()
		}
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	answer.failedAt = current ? current.url() : ''
	await Promise.all(browser.contexts().flatMap((c) => c.pages()).map((p, n) => p.screenshot({ path: `${shots}/failed-${n}.png` }).catch(() => {})))
} finally {
	await browser.close()
	await other?.close()
}

process.stdout.write(JSON.stringify(answer))
