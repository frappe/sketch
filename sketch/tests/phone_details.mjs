// What a check of every screen on a phone found, each looked at again in a real browser with touch.
// `test_phone_details.py` makes the people and the prototypes, reads the JSON this prints on stdout and makes the
// assertions.
//
//   node phone_details.mjs <playwright entry> <setup, as JSON>
//
// In Chromium, and in WebKit when it is installed. The keyboard is acted: `visualViewport` is told that one covers the
// page.
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const { host, port, shots, reader, owner, newcomer, paths } = JSON.parse(setupJson)
const engines = await import(pathToFileURL(playwrightEntry).href)
const ORIGIN = `http://${host}:${port}`
const PHONE = 390
const DESKTOP = 1440
const answer = { errors: [] }
const installed = existsSync(engines.webkit.executablePath()) ? ['chromium', 'webkit'] : ['chromium']

async function look(name, browser) {
	const seen = (answer[name] = {})
	let page
	const still = (ms = 600) => page.waitForTimeout(ms)
	const button = (label, on = page) => on.getByRole('button', { name: label, exact: true })
	const sheet = () => page.getByRole('dialog')
	const tool = (label) => page.locator('[data-annotate-bar]').getByRole('radio', { name: new RegExp(`^${label}`) })
	const height = async (where) => Math.round((await where.boundingBox()).height)
	const go = async (path, ready) => {
		await page.goto(ORIGIN + path, { waitUntil: 'load' })
		await ready.first().waitFor()
		await still()
	}
	/** How much of the screen presses this control, found by hit testing: [width, height]. */
	const area = async (where) => {
		await where.scrollIntoViewIfNeeded()
		return where.evaluate((element) => {
			const { x, y, width, height } = element.getBoundingClientRect()
			const hits = (px, py) => element.contains(document.elementFromPoint(px, py))
			const reach = (dx, dy) => {
				let n = 0
				while (n < 60 && hits(x + width / 2 + dx * (n + 1), y + height / 2 + dy * (n + 1))) n++
				return n
			}
			return [reach(-1, 0) + reach(1, 0) + 1, reach(0, -1) + reach(0, 1) + 1]
		})
	}
	const menuRow = async (row, on = page.locator('article').first()) => {
		await button('Prototype actions', on).click()
		await page.getByRole('menuitem', { name: row }).click()
		await sheet().waitFor()
		await still()
	}
	const focused = () => page.evaluate(() => document.activeElement?.getAttribute('aria-label') ?? '')

	async function part(title, sid, steps, width = PHONE) {
		const thumb = width < 1000
		const context = await browser.newContext({
			viewport: { width, height: 844 },
			deviceScaleFactor: 2,
			hasTouch: thumb,
			isMobile: thumb,
		})
		context.setDefaultTimeout(8000)
		if (sid) await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
		await context.addInitScript(() => {
			if (window !== top) return
			let keyboard = 0
			const view = window.visualViewport
			Object.defineProperty(view, 'height', { get: () => innerHeight - keyboard })
			window.__type = (much) => ((keyboard = much), view.dispatchEvent(new Event('resize')))
		})
		page = await context.newPage()
		page.on('pageerror', (e) => answer.errors.push(`${name} ${title}: ${String(e).slice(0, 300)}`))
		// A thrown error inside Vue is only said on the console.
		page.on('console', (m) => /^(TypeError|ReferenceError)/.test(m.text()) && answer.errors.push(`${name} ${title}: ${m.text().slice(0, 300)}`))
		try {
			seen[title] = await steps()
		} catch (e) {
			seen[title] = `stopped at ${page.url()}: ${String(e).slice(0, 500)}`
		}
		await page.screenshot({ path: `${shots}/${name}-${title.replaceAll(' ', '-')}.png` }).catch(() => {})
		await context.close()
	}

	// The gallery: who invited this person, in words, and the badge that is a link.
	for (const width of [PHONE, DESKTOP]) {
		await part(`invited ${width}`, reader, async () => {
			const card = page.locator('article').filter({ hasText: 'Leave tracker' }).first()
			await go('/?tab=shared', card)
			const badge = card.getByRole('link', { name: /invited you/ })
			return { line: (await card.innerText()).includes('Sketch invited you · Updated'), badge: await area(badge) }
		}, width)
	}

	// A dialog from a card's menu hands the focus back to the menu's button.
	for (const width of [PHONE, DESKTOP]) {
		await part(`focus ${width}`, owner, async () => {
			await go('/', page.locator('article'))
			const out = {}
			for (const row of ['Share…', 'Rename', 'Files', 'History', 'Delete']) {
				await menuRow(row)
				await page.keyboard.press('Escape')
				await sheet().waitFor({ state: 'detached' })
				await still()
				out[row] = await focused()
			}
			return out
		}, width)
		// The same for one that opens over another, from a menu in there.
		await part(`focus inside ${width}`, owner, async () => {
			const closeTop = async () => {
				await (width === PHONE ? button('Back', sheet()).click() : page.keyboard.press('Escape'))
				await still()
			}
			await go('/', page.locator('article'))
			await menuRow('History', page.locator('article').filter({ hasText: 'Leave tracker' }))
			await button('Version actions', sheet()).last().click()
			await page.getByRole('menuitem', { name: 'Restore this version' }).click()
			await page.getByText('Restore this version?').waitFor()
			await still()
			const out = [await focused()]
			await closeTop()
			out.push(await focused())

			await go(paths.comments, button('Annotate'))
			await button('Annotate').click()
			await still()
			await tool('Comment').click()
			await still()
			if (await button('Show comments').count()) await button('Show comments').click()
			await still()
			await button('Comment options').click()
			await page.getByRole('menuitem', { name: 'Delete resolved…' }).click()
			await page.getByText('Delete 1 resolved thread?').waitFor()
			await still()
			await page.keyboard.press('Escape')
			await still()
			return [...out, await focused()]
		}, width)
	}

	// Files and History that cannot be read say what happened and how to go on.
	await part('offline', owner, async () => {
		await go('/', page.locator('article'))
		const out = {}
		for (const [row, address] of [['Files', /sketch\.api\.list_prototype_files/], ['History', /sketch\.api\.list_versions/]]) {
			await page.route(address, (route) => route.abort())
			await menuRow(row)
			const words = await sheet().getByRole('alert').innerText()
			await page.screenshot({ path: `${shots}/${name}-offline-${row}.png` })
			await page.unroute(address)
			await button('Try again', sheet()).click()
			await sheet().getByRole('alert').waitFor({ state: 'detached' })
			await still()
			out[row] = [words.trim(), await sheet().getByText(row === 'Files' ? 'src' : 'Created from a prompt').first().isVisible()]
			await page.keyboard.press('Escape')
			await sheet().waitFor({ state: 'detached' })
			await still()
		}
		return out
	})

	// Room for a thumb: the heart, a version's menu, a toast's ×, the two buttons that connect an agent, and the rows of
	// Settings, each of which has its own bottom edge.
	await part('public', reader, async () => {
		const card = page.locator('article').filter({ hasText: 'Leave for all' })
		await go('/feed', card)
		return area(card.getByRole('button', { name: /like/i }))
	})
	await part('version', owner, async () => {
		await go('/', page.locator('article'))
		await menuRow('History', page.locator('article').filter({ hasText: 'Leave tracker' }))
		return area(button('Version actions', sheet()).last())
	})
	await part('settings', owner, async () => {
		await go('/settings', sheet())
		const rows = await sheet().getByRole('button').evaluateAll((all) =>
			all
				.map((row) => [row, row.getBoundingClientRect()])
				.filter(([, box]) => box.height >= 44 && box.width > 200)
				.map(([row, box]) => row.contains(document.elementFromPoint(box.x + box.width / 2, box.bottom - 2))),
		)
		await sheet().getByText('Agents', { exact: true }).click()
		await still()
		const copy = await area(button('Copy prompt', sheet()))
		const read = await area(button('See what your agent will read', sheet()))
		// Asked and answered with Cancel: nothing breaks on the way out (`errors`).
		await button('Regenerate', sheet()).click()
		await still()
		await button('Cancel', sheet()).click()
		await still()
		return { rows, copy: copy[1], read: read[1] }
	})

	// Reports: the filter is as tall as the others, clear of the tabs over it.
	await part('reports', owner, async () => {
		await go('/reports', page.getByRole('combobox'))
		const tab = await page.getByRole('radio', { name: '30 days' }).boundingBox()
		const under = await page.evaluate(
			([x, y]) => document.elementFromPoint(x, y)?.closest('[role=combobox], [role=radio]')?.getAttribute('role') ?? null,
			[tab.x + tab.width / 2, tab.y + tab.height + 4],
		)
		return { select: await height(page.getByRole('combobox')), under }
	})

	// Signing in, and the pages a stranger sees.
	for (const width of [PHONE, DESKTOP]) {
		await part(`sign in ${width}`, '', async () => {
			const out = {}
			await go('/login', page.getByRole('textbox'))
			await page.screenshot({ path: `${shots}/${name}-login-${width}.png` })
			out.login = [await height(page.locator('#email')), await height(button('Continue'))]
			await go('/feed', button('Sign in'))
			await page.screenshot({ path: `${shots}/${name}-guest-${width}.png` })
			out.public = await height(button('Sign in').last())
			await go(paths.closed, button('Sign in'))
			out.closed = await height(button('Sign in').last())
			return out
		}, width)
	}
	await part('username', newcomer, async () => {
		await go('/welcome', page.locator('#username'))
		return [await height(page.getByLabel('Name', { exact: true })), await height(page.locator('#username').locator('..')), await height(button('Continue'))]
	})

	// The Viewer: a thread, the sheet of comments with a keyboard under it, the tweaks, and the Demo card.
	const annotate = async (path) => {
		await go(path, button('Annotate'))
		await page.frameLocator('iframe').first().getByRole('heading').first().waitFor()
		await button('Annotate').tap()
		await still()
	}
	await part('comments', owner, async () => {
		await annotate(paths.comments)
		await tool('Comment').tap()
		await still()
		await button('Show comments').tap()
		await sheet().waitFor()
		await still()
		const field = sheet().getByRole('textbox')
		const top = async () => Math.round((await field.boundingBox()).y)
		const foot = async () => Math.round((await sheet().boundingBox()).y + (await sheet().boundingBox()).height)
		await field.tap()
		await page.evaluate(() => window.__type(300))
		await still()
		const all = await top()
		await field.fill('thread number 7')
		await still()
		const few = await top()
		await page.screenshot({ path: `${shots}/${name}-comments-search.png` })
		const out = { held: all === few, over: await foot(), rows: await sheet().getByText('thread number').count() }
		await field.fill('')
		await page.evaluate(() => window.__type(0))
		await still()
		out.after = await foot()
		await button('Comment options', sheet()).tap()
		await still()
		// By its role: a screen reader finds it too.
		out.menu = await page.getByRole('menuitem').count()
		await page.keyboard.press('Escape')
		await still()
		await sheet().getByText('thread number 7').tap()
		await page.locator('[data-docked]').waitFor()
		await still()
		out.actions = await area(button('Comment actions'))
		return out
	})
	await part('tweaks', owner, async () => {
		await annotate(paths.states)
		await tool('Tweak').tap()
		await still()
		const hint = page.getByText('Tap an element to tweak it.')
		const out = [await hint.count()]
		await page.locator('[data-laptop-note]').getByRole('button', { name: 'Close' }).tap({ timeout: 1500 }).catch(() => {})
		const spot = await page.frameLocator('iframe').first().getByRole('heading').first().boundingBox()
		await page.touchscreen.tap(spot.x + 20, spot.y + spot.height / 2)
		const box = page.locator('[data-docked]')
		await box.waitFor()
		await box.getByRole('textbox').first().fill('Who is away')
		await button('Close', box).tap()
		await still()
		await page.locator('[data-notes-trigger] button').tap()
		await sheet().waitFor()
		await still()
		return [...out, await hint.count()]
	})
	await part('demo', owner, async () => {
		await go(paths.states, button('Annotate'))
		await page.locator('[data-pill]').getByRole('button', { name: /^Demo/ }).tap()
		await still()
		const edges = []
		for (const picker of ['State: Busy', 'Home layout: Grid']) {
			await button(picker, page.locator('#sketch-demo-card')).tap()
			await still()
			const menu = await page.getByRole('menu').boundingBox()
			edges.push([Math.round(menu.x) >= 8, Math.round(PHONE - menu.x - menu.width) >= 8])
			await page.screenshot({ path: `${shots}/${name}-demo-menu.png` })
			await page.keyboard.press('Escape')
			await still()
		}
		return edges
	})
	await part('toast', owner, async () => {
		await annotate(paths.comments)
		await tool('Comment').tap()
		await still()
		await button('Show comments').tap()
		await sheet().getByText('thread number 3').tap()
		await page.locator('[data-docked]').waitFor()
		await still()
		await button('Thread menu').tap()
		await page.getByRole('menuitem', { name: 'Delete thread' }).tap()
		const toast = page.locator('[data-sonner-toast]').first()
		await toast.waitFor()
		await still()
		await page.screenshot({ path: `${shots}/${name}-toast-up.png` })
		const out = [await area(toast.locator('[data-close-button]')), await area(toast.locator('[data-action]'))]
		await toast.locator('[data-action]').tap()
		await still()
		return out
	})
}

for (const name of installed) {
	const args = name === 'chromium' ? [`--host-resolver-rules=MAP ${host} 127.0.0.1`] : []
	const browser = await engines[name].launch({ args })
	try {
		await look(name, browser)
	} finally {
		await browser.close()
	}
}

process.stdout.write(JSON.stringify(answer))
