// The owner's Viewer bar over a page dialog. `test_bar_over_dialog.py` writes the Prototype, reads the JSON this prints
// on stdout and makes the assertions.
//
//   node bar_over_dialog.mjs <playwright entry> <host> <port> <viewer path> <sid>
//
// Desktop: the bar with no dialog, then with the dialog open: the tint's colour against the page's backdrop, whether
// any button paints above the tint, the tint on hover and on focus, a press on Annotate and on Demo, and Escape in the
// Demo card. Then a 390px
// phone window: the tint, and whether the bar meets the dialog.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, viewerPath, sid] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
// Longer than the tint's 150ms fade.
const FADE_MS = 400

const answer = { errors: [] }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(viewport) {
	const context = await browser.newContext({ viewport })
	await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	const page = await context.newPage()
	page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	await page.goto(`${ORIGIN}${viewerPath}#/`, { waitUntil: 'load', timeout: BOOT_MS })
	let frame
	const deadline = Date.now() + BOOT_MS
	while (!frame && Date.now() < deadline) {
		frame = page.frames().find((f) => f.url().includes('frame=1'))
		if (!frame) await sleep(250)
	}
	if (!frame) throw new Error('the shell never framed the Prototype')
	await frame.getByText('Plan launch').waitFor({ timeout: BOOT_MS })
	await page.locator('[data-pill="device"]').waitFor({ timeout: BOOT_MS })
	return { context, page, frame }
}

const BAR = '[data-pill="device"]'
const TINT = `${BAR} > div[aria-hidden="true"]`
// The page's own open dialog, never one of ours.
const dialogOpen = (f) => f.evaluate(() => [...document.querySelectorAll('[role="dialog"][data-state="open"]')].some((d) => !d.closest('[data-sketch-ui]')))
const tintOpacity = (page) => page.locator(TINT).evaluate((t) => getComputedStyle(t).opacity)

async function openDialog(page, frame) {
	await frame.getByRole('button', { name: 'More' }).click()
	await frame.getByText('Change cover…').click()
	await frame.locator('[role="dialog"][data-state="open"]').waitFor({ timeout: BOOT_MS })
	await page.locator(TINT).waitFor({ timeout: BOOT_MS })
	// The pointer rests away from the bar.
	await page.mouse.move(10, 10)
	await sleep(FADE_MS)
}

try {
	// ---- Desktop
	{
		const { context, page, frame } = await open({ width: 1280, height: 800 })
		await sleep(800)
		answer.closed = { tint: (await page.locator(TINT).count()) > 0 }

		await openDialog(page, frame)
		const d = { tint: (await page.locator(TINT).count()) > 0 }
		d.tintColour = await page.locator(TINT).evaluate((t) => getComputedStyle(t).backgroundColor)
		// The page's backdrop: the see-through fixed layer over the whole viewport.
		d.backdropColour = await frame.evaluate(() => {
			for (const el of document.elementsFromPoint(innerWidth - 24, innerHeight - 24)) {
				const s = getComputedStyle(el)
				const r = el.getBoundingClientRect()
				if (s.position === 'fixed' && r.width >= innerWidth && r.height >= innerHeight && s.backgroundColor !== 'rgba(0, 0, 0, 0)') return s.backgroundColor
			}
			return ''
		})
		d.restOpacity = await tintOpacity(page)
		// Which buttons paint above the tint: with the tint taking the pointer for a moment, the topmost element at each
		// button's middle is the tint unless the button is above it.
		d.buttonsOver = await page.locator(BAR).evaluate((bar) => {
			const tint = bar.querySelector(':scope > div[aria-hidden="true"]')
			tint.style.pointerEvents = 'auto'
			const over = [...bar.querySelectorAll('button, kbd')]
				.filter((b) => {
					const r = b.getBoundingClientRect()
					return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) !== tint
				})
				.map((b) => b.getAttribute('aria-label') || b.textContent.trim())
			tint.style.pointerEvents = ''
			return over
		})
		await page.locator(BAR).hover()
		await sleep(FADE_MS)
		d.hoverOpacity = await tintOpacity(page)
		await page.mouse.move(10, 10)
		await sleep(FADE_MS)
		await page.locator(`${BAR} button`).first().focus()
		await sleep(FADE_MS)
		d.focusOpacity = await tintOpacity(page)
		await page.evaluate(() => document.activeElement?.blur())

		// Annotate turns on, and the dialog stays open to be annotated.
		const annotate = page.locator(`${BAR} button[aria-pressed]`).first()
		await annotate.click()
		await sleep(600)
		d.annotatePressed = await annotate.getAttribute('aria-pressed')
		d.dialogOpenAfterAnnotate = await dialogOpen(frame)
		await annotate.click()
		await sleep(400)

		// Demo opens its card over the open dialog.
		await page.locator(`${BAR} button[aria-controls="sketch-demo-card"]`).click()
		await sleep(600)
		d.cardOpen = await page.locator('#sketch-demo-card').isVisible()
		d.dialogOpenAfterDemo = await dialogOpen(frame)
		// Escape closes the card, the topmost layer, and leaves the dialog under it open.
		await page.keyboard.press('Escape')
		await sleep(600)
		d.cardOpenAfterEscape = await page.locator('#sketch-demo-card').isVisible()
		d.dialogOpenAfterEscape = await dialogOpen(frame)

		await frame.getByRole('button', { name: 'Cancel' }).click()
		await frame.locator('[role="dialog"][data-state="open"]').waitFor({ state: 'detached', timeout: BOOT_MS })
		await sleep(1000)
		d.tintAfterClose = (await page.locator(TINT).count()) > 0
		answer.desktop = d
		await context.close()
	}

	// ---- A phone's window: the page fills it, and the bar sits over the page.
	{
		const { context, page, frame } = await open({ width: 390, height: 844 })
		await openDialog(page, frame)
		const p = { tint: (await page.locator(TINT).count()) > 0 }
		const bar = await page.locator(BAR).boundingBox()
		const box = await frame.locator('[role="dialog"][data-state="open"]').boundingBox()
		p.meetsDialog = bar.x < box.x + box.width && bar.x + bar.width > box.x && bar.y < box.y + box.height && bar.y + bar.height > box.y
		await page.locator(`${BAR} button[aria-pressed]`).first().click()
		await sleep(600)
		p.dialogOpenAfterAnnotate = await dialogOpen(frame)
		answer.phone = p
		await context.close()
	}
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
