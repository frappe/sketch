// A reader opens a Prototype whose own page and styles load from Sketch's address. `test_request_session.py`
// writes the Prototype, reads the JSON this prints on stdout and makes the assertions.
//
//   node request_session.mjs <playwright entry> <chromium|webkit> <origin> <viewer path> <sid>
//
// Exits with 3 when the engine is not installed.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, engine, origin, viewerPath, sid] = process.argv
const playwright = await import(pathToFileURL(playwrightEntry).href)

const { hostname } = new URL(origin)
const args = engine === 'chromium' ? [`--host-resolver-rules=MAP ${hostname} 127.0.0.1`] : []
const browser = await (playwright[engine] ?? playwright.default[engine]).launch({ args }).catch((e) => {
	if (/Executable doesn't exist/.test(e.message)) process.exit(3)
	throw e
})
try {
	const context = await browser.newContext()
	await context.addCookies([{ name: 'sid', value: sid, domain: hostname, path: '/', httpOnly: true, sameSite: 'Lax' }])
	const page = await context.newPage()
	const font = page.waitForRequest((r) => r.url().includes('/sketch-runtime/x.woff2'), { timeout: 60000 })
	await page.goto(origin + viewerPath)
	const asked = await font.then(() => true, () => false)
	const text = await page.frameLocator('iframe').locator('.q').innerText({ timeout: 30000 })
	// The answers to the font and the picture, and the cookies they may carry, take a moment more.
	await page.waitForTimeout(2000)
	const who = await page.evaluate(() => fetch('/api/method/frappe.auth.get_logged_user').then((r) => r.json()))
	console.log(JSON.stringify({ asked, text, who: who.message ?? who.exc_type }))
} finally {
	await browser.close()
}
