// The prototype itself on an enlarged option, in Chromium or WebKit. `test_canvas_live.py` records the Prototype, reads
// the JSON this prints on stdout and makes the assertions.
//
//   node canvas_live.mjs <playwright entry> <json: engine, host, port, viewer, sid, sets, shots>
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, about] = process.argv
const { engine, host, port, viewer, sid, sets, shots } = JSON.parse(about)
const kind = (await import(pathToFileURL(playwrightEntry).href))[engine]
if (!existsSync(kind.executablePath())) {
	console.log(JSON.stringify({ absent: true }))
	process.exit()
}

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
// WebKit has no such switch, and finds a .localhost by itself.
const browser = await kind.launch(engine === 'chromium' ? { args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] } : {})
const context = await browser.newContext({ viewport: { width: 1280, height: 800 } })
await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
const answer = { errors: [], saved: [], looks: {} }

// Where the part of the option is on a page, and the theme of that.
const look = () => {
	const { left, top } = document.querySelector('[data-part]').getBoundingClientRect()
	return { at: [left, top], theme: document.documentElement.dataset.theme }
}
// The outline of that part over the copy, and what it is cut off by: as it is on the page, [left, top, right, bottom].
const outline = (part) => {
	const page = part.parentElement.parentElement.getBoundingClientRect()
	const on = (e) => (({ left, top, right, bottom }) => [left - page.left, top - page.top, right - page.left, bottom - page.top].map((n) => (n * 1280) / page.width))(e.getBoundingClientRect())
	return { at: on(part), within: on(part.parentElement) }
}
async function enlarge(name, theme, act) {
	const page = await context.newPage()
	page.on('pageerror', (e) => answer.errors.push(`${name}: ${String(e).slice(0, 300)}`))
	page.on('request', (r) => r.method() === 'POST' && /theme/.test(r.url()) && answer.saved.push(r.url()))
	const id = `${sets[name]}:one`
	await page.goto(`${ORIGIN}${viewer}?map=1&view=variants&pick=${sets[name]}&theme=${theme}`, { timeout: BOOT_MS })
	await page.locator(`[data-tile-id="${id}"]`).waitFor({ timeout: BOOT_MS })
	await sleep(600)
	await page.locator(`[data-tile-id="${id}"]`).dblclick()
	const copy = page.frameLocator('[role=dialog] iframe[aria-hidden]').locator('[data-part]')
	await copy.waitFor({ timeout: BOOT_MS })
	// It grows out of its tile first, and nothing is at its place until it has.
	await page.locator('[role=dialog]').evaluate((d) => Promise.all([...d.children].flatMap((e) => e.getAnimations()).map((a) => a.finished)).then(() => {}))
	const before = await copy.evaluate(look)
	const around = page.locator('[role=dialog] .peek-part')
	const outlined = [await around.evaluate(outline)]
	if (act) await act(page)
	const live = page.getByText('Live', { exact: true })
	const is = await live.waitFor({ timeout: name === 'Mute' ? 5000 : BOOT_MS }).then(() => true, () => false)
	outlined.push(await around.evaluate(outline))
	const now = { live: is, outlined, moved: act && before.at[1] - (await copy.evaluate(look)).at[1], copy: await copy.evaluate(look) }
	const frame = page.frames().find((f) => f.url().includes('frame=1'))
	if (is) {
		now.page = await frame.evaluate(look)
		// Past the outline of the part and what the page still does by itself.
		await sleep(2200)
		now.later = await frame.evaluate(look)
		const shot = (what) => page.locator('[role=dialog] iframe[title]').first().screenshot({ path: `${shots}/${name}-${theme}-${what}.png` })
		await shot('after')
		const over = (o) => page.locator('[role=dialog] iframe[title]').first().evaluate((f, o) => (f.style.opacity = o), o)
		await over('0')
		await sleep(300)
		await shot('before')
		await over('')
		await sleep(300)
	} else now.over = await page.locator('[role=dialog] iframe[title]').first().evaluate((f) => getComputedStyle(f).opacity)
	answer.looks[`${name} ${theme}${act ? ' scrolled' : ''}`] = now
	return { page, frame, now }
}
const wheel = async (page) => {
	await page.mouse.move(640, 400)
	await page.mouse.wheel(0, -200)
}

for (const theme of ['dark', 'light']) {
	for (const name of ['Far', 'Inside']) {
		await (await enlarge(name, theme)).page.close()
		await (await enlarge(name, theme, wheel)).page.close()
	}
}
const { page, frame, now } = await enlarge('Far', 'dark')
await page.frameLocator('[role=dialog] iframe[title]').getByRole('button', { name: 'Switch' }).click()
await sleep(1000)
now.switched = await frame.evaluate(look)
await page.close()
await (await enlarge('Mute', 'light')).page.close()

await browser.close()
console.log(JSON.stringify(answer))
