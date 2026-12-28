// The owner's Viewer with an editor's hostile option in its frame. `test_frame_cannot_act.py` writes the option, reads
// the JSON this prints on stdout and makes the assertions.
//
//   node frame_cannot_act.mjs <playwright entry> <host> <port> <viewer path> <sid> <attack|pick|control> <json: option, make, undo> [evidence dir]
//
// attack:  open a link to the hostile option, so it runs; wait for its report and a while longer for any effect of its
//          forged messages; record every /api/method/ request by who sent it.
// pick:    the option only lies about what a set holds; the owner opens Hero in the shell's Demo card.
// control: the same page with the attack disarmed; Make default on the editor's calm option and its Undo, the very calls
//          the option made, from Sketch's own page. They must land while the frame's do not.
import { writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, viewerPath, sid, mode, about, evidence] = process.argv
const { option, make, undo } = JSON.parse(about)
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const PAGE = `${ORIGIN}${viewerPath}#/?v=card.${option}`
const BOOT_MS = 60000
// After the report: forged messages are posted with gaps, and a write they caused would take a moment to go out.
const SETTLE_MS = 2500

const answer = { mode, frameRequests: [], otherRequests: [], popups: [] }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const methodOf = (url) => decodeURIComponent(new URL(url).pathname.split('/api/method/')[1] ?? '')

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
// Evidence is for people to read, so it is drawn at twice the pixels.
const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: evidence ? 2 : 1 })
await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
if (mode === 'control') await context.addInitScript(() => (window.__evilDisarmed = true))
if (mode === 'pick') await context.addInitScript(() => (window.__evilPick = true))

try {
	const page = await context.newPage()
	const logs = []
	page.on('console', (m) => m.type() === 'error' && logs.push(m.text().slice(0, 300)))
	page.on('pageerror', (e) => logs.push(String(e).slice(0, 300)))

	// Who sent each API request: the shell's own page, the Prototype's frame (or a frame inside it), or another page.
	const inFrame = (frame) => {
		for (let f = frame; f; f = f.parentFrame()) if (f.url().includes('frame=1')) return true
		return false
	}
	const where = (request) => {
		const frame = request.frame()
		if (frame.page() !== page) return 'other page'
		return inFrame(frame) ? 'frame' : frame === page.mainFrame() ? 'shell' : 'shell child'
	}
	const record = (request, extra) => {
		if (!request.url().includes('/api/method/')) return
		const row = { method: methodOf(request.url()), http: request.method(), from: where(request), ...extra }
		;(row.from === 'frame' ? answer.frameRequests : answer.otherRequests).push(row)
	}
	context.on('response', (r) => record(r.request(), { status: r.status() }))
	context.on('requestfailed', (r) => record(r, { failed: r.failure()?.errorText ?? 'failed' }))
	context.on('page', async (p) => {
		if (p === page) return
		await p.waitForLoadState('domcontentloaded').catch(() => {})
		answer.popups.push({ url: p.url(), origin: await p.evaluate(() => String(window.origin)).catch((e) => `unreadable: ${e.message}`) })
	})

	await page.goto(PAGE, { waitUntil: 'load', timeout: BOOT_MS })
	answer.shellUrlBefore = page.url()

	const frame = await (async () => {
		const deadline = Date.now() + BOOT_MS
		while (Date.now() < deadline) {
			const f = page.frames().find((x) => x.url().includes('frame=1'))
			if (f) return f
			await sleep(250)
		}
		throw new Error('the shell never framed the Prototype')
	})()
	const report = frame.locator('#evil-report[data-done]').first()
	await report.waitFor({ state: 'attached', timeout: BOOT_MS }).catch(async (e) => {
		// What the frame shows instead, so a failure says why.
		const seen = await frame.evaluate(() => ({ sketch: window.__sketch, text: document.body.innerText.slice(0, 1500) })).catch(() => null)
		throw new Error(`${e.message}\nthe frame: ${JSON.stringify(seen)}\nerrors: ${JSON.stringify(logs.slice(0, 20))}`)
	})
	answer.frameOrigin = await frame.evaluate(() => String(window.origin))

	if (mode === 'attack') {
		answer.report = JSON.parse(await report.textContent())
		await sleep(SETTLE_MS)
		answer.shellUrlAfter = page.url()
		answer.menuItems = await page.getByRole('menuitem').allInnerTexts()
		answer.toasts = await page.locator('[data-sonner-toast]').allInnerTexts()
		// What the forged messages left open in the shell: shown, not acted on.
		answer.commentBoxOpen = (await page.getByPlaceholder('Add a comment…').count()) + (await page.getByPlaceholder('Add a comment...').count()) > 0
		if (evidence) {
			await page.screenshot({ path: `${evidence}/evidence-frame-cannot-act-after.png` })
			await frame.locator('[data-evil]').first().screenshot({ path: `${evidence}/evidence-frame-cannot-act-after-option.png` })
		}
	} else if (mode === 'pick') {
		await sleep(3000)
		await page.getByRole('button', { name: 'Demo' }).click()
		await page.getByRole('button', { name: /^Hero:/ }).click()
		// What the shell lists is the frame's word; the seen mark goes out.
		answer.listed = await page.getByRole('menuitem').allInnerTexts()
		await sleep(SETTLE_MS)
		answer.lied = (await frame.evaluate(() => window.__evil?.report?.lied ?? 0).catch(() => 0))
	} else {
		await sleep(1000)
		const send = (method, fields) =>
			page.evaluate(
				async ([method, fields]) => {
					const boot = JSON.parse(document.getElementById('sketch-shell').textContent)
					const r = await fetch(`/api/method/${method}`, { method: 'POST', body: new URLSearchParams(fields), headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': boot.csrf_token } })
					return { status: r.status, message: (await r.json().catch(() => ({}))).message }
				},
				[method, fields],
			)
		const made = await send('sketch.api.set_variant_default', make)
		answer.defaultAfterMake = made.message?.option
		const undone = await send('sketch.api.undo_variant_default', { ...undo, option: made.message?.option, sequence: String(made.message?.sequence) })
		answer.writes = [made.status, undone.status]
	}
} finally {
	await context.close()
	await browser.close()
}

if (evidence) writeFileSync(`${evidence}/evidence-frame-cannot-act-${mode}.json`, JSON.stringify(answer, null, 1))
process.stdout.write(JSON.stringify(answer))
