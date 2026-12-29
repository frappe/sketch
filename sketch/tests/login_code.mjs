// The code step of /login after a refused code, the feed's two Sign in buttons, and the one on the page for a
// prototype that does not open, in a real browser.
// `test_login_code.py` reads the JSON this prints on stdout and makes the assertions.
//
//   node login_code.mjs <playwright entry> <host> <port>
//
// The two sign-in calls are answered here, so no email goes out and no account is made.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const REFUSAL = "That code didn't work"
const answer = { errors: [], sent: [], feed: {} }
/** The page to come back to after login, as the browser keeps it, or null. */
const remembered = async (context) => {
	const kept = (await context.cookies()).find((cookie) => cookie.name === 'sketch_after_login')
	return kept ? kept.value : null
}

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

/** The step as a person finds it: the boxes, where the cursor is, and what a screen reader is told. */
const look = (page) =>
	page.evaluate(() => {
		const boxes = [...document.querySelectorAll('#code input')]
		const error = document.getElementById('code-error')
		const focused = document.activeElement
		const described = focused.getAttribute('aria-describedby')
		return {
			boxes: boxes.map((box) => box.value),
			focus: boxes.indexOf(focused),
			error: error.hidden ? '' : error.textContent,
			role: error.getAttribute('role'),
			invalid: focused.getAttribute('aria-invalid'),
			description: described ? document.getElementById(described).textContent : null,
		}
	})

async function refuse(page) {
	const refused = page.waitForResponse('**/sketch.sign_in.verify_code')
	await page.keyboard.type('000000')
	await refused
	await page.locator('#code-error').filter({ hasText: REFUSAL }).waitFor()
	return look(page)
}

try {
	{
		const page = await browser.newPage()
		page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
		await page.route('**/sketch.sign_in.send_code', (route) => route.fulfill({ json: { message: { resend_in: 7 } } }))
		await page.route('**/sketch.sign_in.verify_code', (route) => {
			answer.sent.push(route.request().postDataJSON().code)
			const message = JSON.stringify([JSON.stringify({ message: REFUSAL })])
			return route.fulfill({ status: 417, json: { exc_type: 'ValidationError', _server_messages: message } })
		})
		await page.goto(`${ORIGIN}/login`)
		await page.fill('#email', 'code@example.com')
		await page.keyboard.press('Enter')
		await page.locator('#step-code').waitFor()
		answer.locked = await page.locator('#resend').innerText()

		answer.refused = await refuse(page)
		await page.keyboard.press('Backspace')
		await page.keyboard.press('ArrowRight')
		await page.keyboard.press('Backspace')
		await page.keyboard.type('x')
		answer.notADigit = await look(page)
		await page.keyboard.type('1')
		answer.firstDigit = await look(page)
		await page.keyboard.type('2345')
		answer.sentBeforeTheSixth = answer.sent.length
		await page.keyboard.type('6')
		await page.locator('#code-error').filter({ hasText: REFUSAL }).waitFor()
		answer.refusedAgain = await look(page)
		await page.close()
	}

	// Each button, from a feed a person reached after backing out of /settings.
	for (const [name, find] of [
		['hero', (page) => page.locator('section', { hasText: 'Design with your agent' }).getByRole('button', { name: 'Sign in' })],
		['bar', (page) => page.getByRole('button', { name: 'Sign in' }).first()],
	]) {
		const context = await browser.newContext()
		const page = await context.newPage()
		const places = []
		await page.route('**/sketch.api.sign_in_pressed', (route) => {
			places.push(route.request().postDataJSON().place)
			return route.fulfill({ json: {} })
		})
		await page.goto(`${ORIGIN}/feed?sort=new`)
		await find(page).waitFor()
		await page.evaluate(() => (document.cookie = 'sketch_after_login=%2Fsettings; path=/'))
		await find(page).click()
		await page.waitForURL('**/login')
		answer.feed[name] = { places, kept: await remembered(context) }
		await context.close()
	}

	// The page for a prototype that does not open, at one of the prototype's own pages.
	{
		const context = await browser.newContext()
		const page = await context.newPage()
		await page.goto(`${ORIGIN}/u/nobody-here/nothing?key=secret&theme=dark#/deals?s=deals.loading`)
		await page.getByRole('button', { name: 'Sign in' }).click()
		await page.waitForURL('**/login')
		answer.closed = decodeURIComponent(await remembered(context))
		await context.close()
	}
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
