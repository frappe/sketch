// A page on another site posts a live code of its author's own to Sketch, in Chromium and WebKit, and then /login enters
// the same code. `test_other_site_sign_in.py` reads the JSON this prints on stdout and makes the assertions.
//
//   node other_site_sign_in.mjs <playwright entry> <host> <port> <email>=<code> <email>=<code>
//
// One address for each browser. Its answer is null when that browser is not installed.
import { createServer } from 'node:http'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, ...codes] = process.argv
const playwright = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const METHOD = 'sketch.sign_in.verify_code'

const field = (name, value) => `<input type="hidden" name='${name}' value='${value}'>`

/** What the page may try. A form's `text/plain` body is `name=value`, so the "=" hides in a string of the JSON. */
const attacks = (email, code) => {
	const inputs = field('email', email) + field('code', code)
	const query = new URLSearchParams({ email, code })
	const json = JSON.stringify({ email, code, x: '' }).slice(0, -2)
	const form = (action, enctype, body) =>
		`<form method="post" action="${ORIGIN}${action}" enctype="${enctype}">${body}<button>Go</button></form>`
	const urlencoded = 'application/x-www-form-urlencoded'
	return {
		form: form(`/api/method/${METHOD}`, urlencoded, inputs),
		multipart: form(`/api/method/${METHOD}`, 'multipart/form-data', inputs),
		text: form(`/api/method/${METHOD}`, 'text/plain', field(json, '"}')),
		textAndQuery: form(`/api/method/${METHOD}?${query}`, 'text/plain', field(json, '"}')),
		query: form(`/api/method/${METHOD}?${query}`, urlencoded, ''),
		v2: form(`/api/v2/method/${METHOD}`, urlencoded, inputs),
		cmd: form(`/?cmd=${METHOD}`, urlencoded, inputs),
	}
}

let html = ''
const evil = createServer((_request, response) => response.setHeader('content-type', 'text/html').end(html))
await new Promise((ready) => evil.listen(0, '127.0.0.1', ready))
const EVIL = `http://127.0.0.1:${evil.address().port}/`

const user = async (context) => {
	const found = (await context.cookies(ORIGIN)).find((cookie) => cookie.name === 'user_id')
	return found ? decodeURIComponent(found.value) : 'Guest'
}

async function run(name, email, code) {
	const args = name === 'chromium' ? [`--host-resolver-rules=MAP ${host} 127.0.0.1`] : []
	let browser
	try {
		browser = await playwright[name].launch({ args })
	} catch (e) {
		if (String(e).includes("Executable doesn't exist")) return null
		throw e
	}
	try {
		const seen = { attacks: {} }
		for (const [label, body] of Object.entries(attacks(email, code))) {
			html = body
			const context = await browser.newContext()
			const page = await context.newPage()
			await page.goto(`${ORIGIN}/login`)
			await page.goto(EVIL)
			const [answer] = await Promise.all([
				page.waitForResponse((response) => response.url().startsWith(ORIGIN) && response.request().method() === 'POST'),
				page.click('button'),
			])
			await page.waitForLoadState()
			seen.attacks[label] = { status: answer.status(), user: await user(context) }
			await context.close()
		}

		// A script of the page's: a body with no type, and JSON, which the browser asks about first.
		const context = await browser.newContext()
		const page = await context.newPage()
		html = ''
		await page.goto(EVIL)
		await page.evaluate(
			async ([url, body]) => {
				const post = (options) => fetch(url, { method: 'POST', credentials: 'include', body, ...options }).catch(() => {})
				await post({ mode: 'no-cors', body: new Blob([body]) })
				await post({ headers: { 'Content-Type': 'application/json' } })
			},
			[`${ORIGIN}/api/method/${METHOD}`, JSON.stringify({ email, code })],
		)
		seen.script = await user(context)

		// The person who has the code, on /login itself. The code still works.
		await page.route('**/sketch.sign_in.send_code', (route) => route.fulfill({ json: { message: { resend_in: 7 } } }))
		await page.goto(`${ORIGIN}/login`)
		await page.fill('#email', email)
		await page.keyboard.press('Enter')
		await page.locator('#step-code').waitFor()
		await page.keyboard.type(code)
		await page.waitForURL((url) => url.pathname !== '/login')
		seen.login = await user(context)
		return seen
	} finally {
		await browser.close()
	}
}

const answer = {}
try {
	for (const [index, name] of ['chromium', 'webkit'].entries()) {
		const [email, code] = codes[index].split('=')
		answer[name] = await run(name, email, code)
	}
} finally {
	evil.close()
}
process.stdout.write(JSON.stringify(answer))
