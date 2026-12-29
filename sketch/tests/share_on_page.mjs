// Share on the owner's own Page, in a real browser. `test_share_on_page.py` makes the people and the pages, reads the
// JSON this prints on stdout and makes the assertions.
//
//   node share_on_page.mjs <playwright entry> <host> <port> <owner sid> <editor sid> <reader sid> <page path>
//     <prototype path> <shots dir>
//
// Both pages are public and the owner's. The editor is invited to the Page.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, ownerSid, editorSid, readerSid, pagePath, designPath, shots] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const STEP_MS = 10000
const WAITING = 'd2t-waiting@example.com'
const answer = { errors: [], others: {} }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
let current = null
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(path, sid, width = 1280, before = null) {
	const context = await browser.newContext({ viewport: { width, height: 800 }, permissions: ['clipboard-read', 'clipboard-write'] })
	if (sid) await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	page.setDefaultTimeout(STEP_MS)
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	await before?.(page)
	await page.goto(ORIGIN + path, { waitUntil: 'load', timeout: BOOT_MS })
	return { context, page }
}
const shareOn = (page) => page.locator('[data-sketch-ui="share"] button')
const dialogOn = (page) => page.getByRole('dialog', { name: 'Share' })
const drawn = (page) => page.frameLocator('iframe').getByText('Line 1 of the page.').waitFor({ timeout: BOOT_MS })
const rowOn = (page) => page.frameLocator('iframe').locator('nav[aria-label="On this page"] > div')
const focused = (page) => page.evaluate(() => document.activeElement?.textContent?.trim().slice(0, 40) ?? '')
const keyOf = (url) => new URL(url).searchParams.get('key') ?? ''
const clipboard = (page) => page.evaluate(() => navigator.clipboard.readText())

async function openShare(page) {
	await shareOn(page).click()
	await dialogOn(page).locator('li').first().waitFor()
}
async function choose(page, name) {
	const saved = page.waitForResponse((r) => r.url().includes('set_access') && r.ok())
	await dialogOn(page).getByRole('combobox', { name: /Who can open it/ }).click()
	await page.getByRole('option', { name }).click()
	await saved
	await sleep(300)
	return keyOf(page.url())
}

try {
	// ---- Everyone who is not the owner of a Page. The wait is past the moment the owner's code would have come.
	for (const [who, path, sid] of [
		['editor', pagePath, editorSid],
		['reader', pagePath, readerSid],
		['guest', pagePath, ''],
		['ownPrototype', designPath, ownerSid],
	]) {
		const { context, page } = await open(path, sid)
		await drawn(page)
		await sleep(1500)
		answer.others[who] = {
			buttons: await page.getByRole('button', { name: 'Share', exact: true }).count(),
			code: await page.evaluate(() => performance.getEntriesByType('resource').filter((e) => /PageShare|ShareDialog/.test(e.name)).length),
		}
		await context.close()
	}
	{
		const { context, page } = await open(pagePath, readerSid, 390)
		await drawn(page)
		await sleep(1500)
		answer.readerContentsMargin = await rowOn(page).evaluate((row) => getComputedStyle(row).marginRight)
		await context.close()
	}
	// ---- The page alone: what a card picture and `check` draw
	{
		const { context, page } = await open(`${pagePath}?frame=1`, ownerSid)
		await page.getByText('Line 1 of the page.').waitFor({ timeout: BOOT_MS })
		answer.frameButtons = await page.getByRole('button', { name: 'Share', exact: true }).count()
		await context.close()
	}

	// ---- Its place, at two widths
	answer.boxes = {}
	for (const width of [390, 1280]) {
		const { context, page } = await open(pagePath, ownerSid, width)
		await shareOn(page).waitFor({ timeout: BOOT_MS })
		answer.boxes[width] = await shareOn(page).evaluate((el) => {
			const box = el.getBoundingClientRect()
			return { top: box.top, right: innerWidth - box.right }
		})
		if (width === 390) {
			// Deep in the page the row is stuck to the top; scrolled to its end, its last link is clear of Share.
			answer.contents = await rowOn(page).evaluate(async (row) => {
				scrollTo(0, 900)
				await new Promise((done) => setTimeout(done, 500))
				row.scrollTo({ left: 9999 })
				return { last: Math.min(row.lastElementChild.getBoundingClientRect().right, row.getBoundingClientRect().right) }
			})
			answer.contents.share = (await shareOn(page).boundingBox()).x
		}
		await page.screenshot({ path: `${shots}/share-on-page-${width}.png` })
		await context.close()
	}

	// ---- Pressed before its code is there, then the dialog's own work
	{
		const slow = (page) => page.route(/PageShare/, async (route) => (await sleep(1500), route.continue()))
		const { context, page } = await open(pagePath, ownerSid, 1280, slow)
		await shareOn(page).waitFor({ timeout: BOOT_MS })
		await openShare(page)
		await page.keyboard.press('Escape')
		await dialogOn(page).waitFor({ state: 'detached' })
		answer.focusAfter = { early: await focused(page) }

		await openShare(page)
		const link = await choose(page, 'Anyone with the link')
		await dialogOn(page).getByRole('button', { name: 'Copy link' }).click()
		await sleep(300)
		answer.address = { link: { key: link, copied: keyOf(await clipboard(page)) } }
		answer.address.invited = await choose(page, /Only invited/)
		answer.address.linkAgain = await choose(page, 'Anyone with the link')
		answer.address.public = await choose(page, 'Public')

		// The title with its help line, and the select beside them; the step for a work email opens under both, with the focus in its field.
		const select = dialogOn(page).getByRole('combobox', { name: 'Who can open it', exact: true })
		const box = (where) => where.evaluate((el) => (({ left, right, top, bottom }) => ({ left, right, top, bottom, middle: (top + bottom) / 2 }))(el.getBoundingClientRect()))
		answer.accessRow = {
			title: await box(dialogOn(page).getByText('Who can open it', { exact: true })),
			help: await box(dialogOn(page).locator('.share-access [data-slot=description]')),
			select: await box(select),
			invite: await box(dialogOn(page).getByRole('button', { name: 'Invite', exact: true })),
			described: await select.evaluate((el) => document.getElementById(el.getAttribute('aria-describedby'))?.textContent.trim()),
		}
		await select.click()
		await page.getByRole('option', { name: 'Anyone at your organisation' }).click()
		await sleep(600)
		answer.accessRow.typing = await page.evaluate(() => document.activeElement.type)
		await dialogOn(page).getByRole('button', { name: 'Cancel' }).click()

		// Both toasts sit outside the dialog.
		await dialogOn(page).getByRole('combobox', { name: 'Invite people' }).fill(WAITING)
		await dialogOn(page).getByRole('button', { name: 'Invite', exact: true }).click()
		await page.evaluate(() => navigator.clipboard.writeText(''))
		await page.locator('[data-sonner-toast]', { hasText: 'Invited. Send them the link' }).getByRole('button', { name: 'Copy link' }).click()
		await sleep(500)
		answer.copyLinkToast = { copied: (await clipboard(page)).includes(pagePath), dialogs: await dialogOn(page).count() }
		await page.screenshot({ path: `${shots}/share-on-page-dialog.png` })

		const row = dialogOn(page).locator('li', { hasText: WAITING })
		await row.getByRole('button').click()
		await page.getByRole('menuitem', { name: 'Remove' }).click()
		await row.waitFor({ state: 'detached' })
		answer.undoToast = { removed: await row.count() }
		await page.getByRole('button', { name: 'Undo' }).click()
		await row.waitFor()
		answer.undoToast.back = await row.count()
		answer.undoToast.dialogs = await dialogOn(page).count()

		const annotating = () => page.locator('[data-sketch-ui="variants"] button[aria-pressed]').first().getAttribute('aria-pressed')
		await dialogOn(page).getByRole('button', { name: 'Copy link' }).focus()
		await page.keyboard.press('n')
		await sleep(400)
		answer.annotateBar = { inDialog: (await annotating()) === 'true' }
		await page.keyboard.press('Escape')
		await dialogOn(page).waitFor({ state: 'detached' })
		answer.focusAfter.escape = await focused(page)
		await page.keyboard.press('n')
		await sleep(600)
		answer.annotateBar.onPage = (await annotating()) === 'true'
		await context.close()
	}

	// ---- A large picture of the page's own, paper, and a read that fails once
	{
		const { context, page } = await open(pagePath, ownerSid)
		await shareOn(page).waitFor({ timeout: BOOT_MS })
		await page.frameLocator('iframe').getByRole('button', { name: 'Open large' }).click()
		await sleep(500)
		answer.largePicture = { open: await shareOn(page).isVisible() }
		await page.keyboard.press('Escape')
		await sleep(500)
		answer.largePicture.closed = await shareOn(page).isVisible()
		await page.emulateMedia({ media: 'print' })
		answer.shownInPrint = await shareOn(page).isVisible()
		await page.emulateMedia({ media: 'screen' })

		await page.route(/share_info/, (route) => route.abort())
		await shareOn(page).click()
		const retry = dialogOn(page).getByRole('button', { name: 'Try again' })
		await retry.waitFor()
		answer.failedRead = { retry: await retry.count() }
		await page.unroute(/share_info/)
		await retry.click()
		await dialogOn(page).locator('li', { hasText: '(you)' }).waitFor()
		// The owner and the editor; the address invited above is not counted.
		answer.failedRead.people = await dialogOn(page).locator('li', { hasNotText: WAITING }).count()
		await context.close()
	}

	// ---- An organisation with a long address
	{
		const { context, page } = await open(pagePath, ownerSid, 390, (page) =>
			page.route(/share_info/, async (route) => {
				const response = await route.fetch()
				const json = await response.json()
				Object.assign(json.data, { access: 'domain', domain: 'international-procurement-and-logistics.example-holdings.co.uk' })
				await route.fulfill({ response, json })
			}),
		)
		await shareOn(page).waitFor({ timeout: BOOT_MS })
		await openShare(page)
		await sleep(400)
		const select = dialogOn(page).getByRole('combobox', { name: 'Who can open it', exact: true })
		answer.longDomain = await select.evaluate((el) => {
			const row = el.parentElement
			const text = [...el.querySelectorAll('span')].find((one) => one.scrollWidth > one.clientWidth + 1)
			return { share: el.offsetWidth / row.offsetWidth, cut: text && getComputedStyle(text).textOverflow, title: row.querySelector('label span').getClientRects().length }
		})
		await select.click()
		await sleep(400)
		answer.longDomain.list = await page.getByRole('listbox').evaluate((el) => {
			const box = el.getBoundingClientRect()
			return { inside: box.left >= 0 && box.right <= innerWidth, cut: [...el.querySelectorAll('*')].filter((one) => one.clientWidth && one.scrollWidth > one.clientWidth + 1).length }
		})
		await context.close()
	}

	// ---- The session ends while the page is open, at an address with a secret
	{
		const { context, page } = await open(`${pagePath}?key=d2t-secret`, ownerSid)
		await shareOn(page).waitFor({ timeout: BOOT_MS })
		await sleep(1000)
		await context.clearCookies()
		answer.signedOut = { beforePress: await page.getByText("You're signed out.").count() }
		await page.route('**/login', (route) => route.fulfill({ body: 'login' }))
		await shareOn(page).click()
		const ended = page.getByRole('dialog', { name: "You're signed out." })
		await ended.waitFor()
		answer.signedOut.said = await ended.count()
		await page.screenshot({ path: `${shots}/share-on-page-signed-out.png` })
		await page.getByRole('button', { name: 'Sign in' }).click()
		await page.waitForURL('**/login')
		const kept = (await context.cookies()).find((c) => c.name === 'sketch_after_login')
		answer.signedOut.remembered = decodeURIComponent(decodeURIComponent(kept?.value ?? ''))
		await context.close()
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	await current?.screenshot({ path: `${shots}/share-on-page-failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
