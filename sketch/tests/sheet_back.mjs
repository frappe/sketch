// The browser's Back with a sheet open, on a phone. `test_sheet_back.py` makes the person and the prototype, reads the
// JSON this prints on stdout and makes the assertions.
//
//   node sheet_back.mjs <playwright entry> <setup, as JSON>
//
// In Chromium, and in WebKit when it is installed. Every walk starts on /feed, so a Back that leaves the page shows.
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const { host, port, sid, path, pagePath } = JSON.parse(setupJson)
const engines = await import(pathToFileURL(playwrightEntry).href)
const ORIGIN = `http://${host}:${port}`
const answer = { errors: [] }
const installed = existsSync(engines.webkit.executablePath()) ? ['chromium', 'webkit'] : ['chromium']

async function walks(name, browser) {
	const seen = (answer[name] = {})
	let page
	const still = () => page.waitForTimeout(500)
	const sheet = () => page.getByRole('dialog')
	const button = (label, on = page) => on.getByRole('button', { name: label, exact: true })
	/** Where the person is: the page, and the titles of what is open over it. */
	const at = async () => {
		await still()
		const titles = await page.locator('[role=dialog] h2').allInnerTexts()
		return [new URL(page.url()).pathname, ...titles.map((one) => one.trim())].join(' > ')
	}
	const move = async (go) => {
		await page.evaluate((way) => void setTimeout(() => history[way]()), go)
		return at()
	}
	/** After a Back that may load another document. */
	const leave = async () => {
		await page.evaluate(() => void setTimeout(() => history.back()))
		await page.waitForURL('**/feed')
		return at()
	}
	const settings = async () => {
		await button('Settings').first().click()
		return at()
	}
	async function walk(title, steps, width = 390) {
		const thumb = width < 1000
		const context = await browser.newContext({ viewport: { width, height: 844 }, hasTouch: thumb, isMobile: thumb })
		context.setDefaultTimeout(8000)
		await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
		page = await context.newPage()
		// WebKit says this of a request that was cut off because the page was left.
		const cut = (e) => String(e).includes('due to access control checks')
		page.on('pageerror', (e) => cut(e) || answer.errors.push(`${name} ${title}: ${String(e).slice(0, 300)}`))
		await page.goto(`${ORIGIN}/feed`, { waitUntil: 'load' })
		await page.getByRole('radio', { name: 'Personal' }).click()
		await button('New prototype').first().waitFor()
		try {
			seen[title] = await steps()
		} catch (e) {
			seen[title] = `stopped at ${await at().catch(() => '?')}: ${String(e).slice(0, 400)}`
		}
		await context.close()
	}

	await walk('back closes it, then leaves', async () => [await settings(), await move('back'), await move('back')])
	await walk('one page at a time', async () => {
		await settings()
		await sheet().getByText('Profile', { exact: true }).click()
		await still()
		await button('Delete account', sheet()).click()
		return [await at(), await move('back'), await move('back'), await move('back'), await move('back')]
	})
	await walk('closed by hand leaves nothing behind', async () => {
		const ways = []
		for (const close of [() => page.keyboard.press('Escape'), () => page.mouse.click(195, 60)]) {
			await settings()
			await close()
			ways.push(await at())
		}
		// Two pages closed at once.
		await settings()
		await sheet().getByText('Profile', { exact: true }).click()
		await button('Delete account', sheet()).click()
		await still()
		await page.keyboard.press('Escape')
		return [...ways, await at(), await move('back')]
	})
	await walk('forward brings nothing back', async () => {
		await settings()
		const out = [await move('back'), await move('forward')]
		return [...out, await settings(), await move('back'), await move('back')]
	})
	await walk('a reload', async () => {
		await settings()
		await page.reload({ waitUntil: 'load' })
		await button('New prototype').first().waitFor()
		return [await at(), await move('back')]
	})
	await walk('the address of settings', async () => {
		const out = []
		for (const close of [() => page.evaluate(() => void setTimeout(() => history.back())), () => page.keyboard.press('Escape')]) {
			await page.goto(`${ORIGIN}/feed`, { waitUntil: 'load' })
			await page.goto(`${ORIGIN}/settings`, { waitUntil: 'load' })
			await sheet().waitFor()
			out.push(await at())
			await page.reload({ waitUntil: 'load' })
			await sheet().waitFor()
			out.push(await at())
			await close()
			out.push(await at(), await leave())
		}
		return out
	})
	await walk('a link that closes the sheet', async () => {
		await settings()
		await page.evaluate(() => {
			document.querySelector('a[href="/feed"], [role=radio][aria-checked=false]').click()
			document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
		})
		return [await at(), await move('back'), await move('back')]
	})
	await walk('leaving for another document as it closes', async () => {
		await settings()
		await page.evaluate(() => {
			document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
			location.assign('/changelog')
		})
		await page.waitForURL('**/changelog', { timeout: 8000 }).catch(() => {})
		return [await at()]
	})
	await walk('at work it stays', async () => {
		let answerRename
		await page.route(/sketch\.api\.(rename|update|set)[a-z_]*/, async (route) => {
			await new Promise((resolve) => (answerRename = resolve))
			await route.continue()
		})
		await page.locator('article').getByRole('button', { name: 'Prototype actions' }).first().click()
		await page.getByRole('menuitem', { name: 'Rename' }).click()
		await sheet().getByRole('textbox').fill('Leave, renamed')
		await button('Rename', sheet()).click()
		const out = [await at(), await move('back')]
		answerRename()
		await sheet().waitFor({ state: 'detached' })
		return [...out, await at(), await move('back')]
	})
	await walk('on a desktop', async () => {
		const length = await page.evaluate(() => history.length)
		await settings()
		const same = length === (await page.evaluate(() => history.length))
		return [same, (await move('back')).split(' > ')[0]]
	}, 1440)

	// The Viewer: its sheets, and a comment on another page of the prototype, which the frame has to go to.
	const shown = () => page.frameLocator('iframe').first().getByRole('heading').innerText()
	const comments = async () => {
		if (!(await page.locator('[data-annotate-bar]').count())) await button('Annotate').click()
		await still()
		await page.locator('[data-annotate-bar]').getByRole('radio', { name: /^Comment/ }).click()
		await still()
		await button('Show comments').click()
		return at()
	}
	const viewer = async (to = path) => {
		await page.goto(`${ORIGIN}/feed`, { waitUntil: 'load' })
		await page.goto(ORIGIN + to, { waitUntil: 'load' })
		await page.frameLocator('iframe').first().getByRole('heading').waitFor()
		await button('Annotate').waitFor()
		await still()
	}
	await walk('comments in the viewer', async () => {
		await viewer()
		const out = [await comments(), await move('back')]
		// A question over the list: Back closes the question alone.
		await comments()
		await button('Comment options').click()
		await page.getByRole('menuitem', { name: 'Delete resolved…' }).click()
		out.push(await at(), await move('back'))
		await page.keyboard.press('Escape')
		return [...out, await at(), await leave()]
	})
	await walk('notes in the viewer', async () => {
		await viewer()
		await button('Annotate').click()
		await still()
		await page.locator('[data-annotate-bar]').getByRole('radio', { name: /^Note/ }).click()
		await still()
		// Clear of the pin that the browser before this one left.
		await page.touchscreen.tap(name === 'chromium' ? 60 : 200, 30)
		await page.locator('[data-docked]').getByRole('textbox').fill('Say whose leave it is')
		await page.keyboard.press('Enter')
		await page.locator('[data-notes-trigger] button').click()
		return [await at(), await move('back'), await leave()]
	})
	await walk('share in the viewer', async () => {
		await viewer(pagePath)
		await button('Share').click()
		return [await at(), await move('back'), await leave()]
	})
	// Who can open the page, chosen in its Share sheet. The address says it: at the link level it has the link's key.
	await walk('the address of a page', async () => {
		const says = async () => {
			await still()
			const { hash, searchParams } = new URL(page.url())
			return `${hash} ${searchParams.has('key') ? 'with' : 'without'} its key`
		}
		const choose = async (level) => {
			await button('Share').click()
			await page.locator('.share-access [data-slot=trigger]').click()
			await page.getByRole('option', { name: level }).click()
			return says()
		}
		const back = async () => {
			await page.evaluate(() => void setTimeout(() => history.back()))
			return says()
		}
		await viewer(pagePath)
		const out = {}
		const ways = {
			back,
			Escape: () => page.keyboard.press('Escape'),
			'a press outside': () => page.mouse.click(195, 60),
			'a wide window': async () => {
				await page.setViewportSize({ width: 1000, height: 844 })
				await says()
				await page.keyboard.press('Escape')
				await sheet().waitFor({ state: 'detached' })
				await page.setViewportSize({ width: 390, height: 844 })
			},
			'a reload': async () => {
				await page.reload({ waitUntil: 'load' })
				await button('Share').waitFor()
			},
		}
		let level = 'Anyone with the link'
		for (const [way, close] of Object.entries(ways)) {
			out[way] = [await choose(level)]
			await close()
			out[way].push(await says(), await sheet().count())
			level = level === 'Public' ? 'Anyone with the link' : 'Public'
		}
		// The page itself goes somewhere under the sheet, by a redirect.
		await button('Share').click()
		await still()
		await page.frames().find((one) => one.url().includes('frame=1')).evaluate(() => location.replace('#/team'))
		out['another page'] = [await says(), await back(), await shown()]
		out.last = await leave().catch(at)
		return out
	})
	await walk('a comment on another page', async () => {
		await viewer()
		await comments()
		const out = [await shown()]
		await sheet().getByText('Is this the right page?').click()
		await page.locator('[data-docked]').waitFor()
		out.push(await at(), await shown())
		await still()
		out.push(await shown())
		await page.locator('[data-docked]').getByRole('button', { name: 'Close' }).click()
		await move('back')
		return [...out, await shown(), await leave()]
	})
}

for (const name of installed) {
	const args = name === 'chromium' ? [`--host-resolver-rules=MAP ${host} 127.0.0.1`] : []
	const browser = await engines[name].launch({ args })
	try {
		await walks(name, browser)
	} finally {
		await browser.close()
	}
}

process.stdout.write(JSON.stringify(answer))
