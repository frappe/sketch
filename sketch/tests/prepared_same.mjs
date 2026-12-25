// Opens each Prototype twice, today's page and the prepared one, takes the same steps in both, and says where a
// computed style of any element differs. `test_prepared.py` makes the documents, reads the JSON this prints and asserts.
//
//   node prepared_same.mjs <playwright entry> <host> <port> <cases json path>
//
// A case is { name, today, prepared, steps, headers }. The documents are answered from here, so the site's own setting
// does not matter, and everything they load comes from the web server. A step is JavaScript run in the page.
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, casesPath] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const cases = JSON.parse(readFileSync(casesPath, 'utf8'))

const BOOT_MS = 30000
// How long the two may take to agree: styles arrive after the step that needs them.
const AGREE_MS = 8000
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

// Every element with all it computes to, sizes included, as one string each. Not the variables: the browser lists those
// in any order, and one that matters shows in what uses it.
const styles = () =>
	[...document.querySelectorAll('body, body *:not(script, style)')].map((el) => {
		const computed = getComputedStyle(el)
		return `${el.tagName}.${el.getAttribute('class') ?? ''} ` + [...computed].filter((name) => !name.startsWith('--')).map((name) => `${name}:${computed.getPropertyValue(name)}`).join(';')
	})

const browser = await chromium.launch({
	args: [
		`--host-resolver-rules=MAP ${host} 127.0.0.1`,
		// To Chromium a document answered from here is not from this machine, and then may not load from it.
		'--disable-features=LocalNetworkAccessChecks',
	],
})

async function open(html, headers) {
	const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' })
	const page = await context.newPage()
	const loaded = []
	const said = []
	page.on('console', (message) => said.push(message.text().slice(0, 300)))
	page.on('pageerror', (error) => said.push(String(error).slice(0, 300)))
	const url = `http://${host}:${port}/u/prepared/same?frame=1`
	page.on('request', (request) => loaded.push(new URL(request.url()).pathname.split('/').at(-1)))
	await page.route(url, (route) => route.fulfill({ status: 200, headers, body: html }))
	await page.goto(url, { timeout: BOOT_MS })
	await page.waitForFunction(() => window.__sketch && document.getElementById('tw-runtime'), null, { timeout: BOOT_MS }).catch((error) => {
		throw new Error(`the page never drew: ${error.message.split('\n')[0]} ${said.join(' | ')}`)
	})
	return { page, loaded }
}

function difference(today, prepared) {
	if (today.length !== prepared.length) return `${today.length} elements, and ${prepared.length} prepared`
	const at = today.findIndex((text, i) => text !== prepared[i])
	if (at < 0) return null
	const [a, b] = [today[at].split(';'), prepared[at].split(';')]
	const i = a.findIndex((text, i) => text !== b[i])
	return `${a[0].slice(0, 120)}: ${a[i]}, and prepared ${b[i]}`
}

async function agree(today, prepared) {
	let said = 'never compared'
	for (const end = Date.now() + AGREE_MS; said && Date.now() < end; await sleep(100))
		said = difference(await today.page.evaluate(styles), await prepared.page.evaluate(styles))
	return said
}

const answer = {}
try {
	for (const { name, today, prepared, steps, headers } of cases) {
		const pages = [await open(today, headers), await open(prepared, headers)]
		const differences = [await agree(...pages)]
		for (const step of steps) {
			for (const { page } of pages) await page.evaluate(step)
			// Both agree right after a step too, before either has the new style.
			await sleep(700)
			differences.push(await agree(...pages))
		}
		const elements = await pages[1].page.evaluate(() => document.querySelectorAll('#app *').length)
		const loaded = pages[1].loaded.filter((file) => /^(compiler|tailwind)\.js$/.test(file))
		// How often the real engine ran, when it had to come in. Each time holds the page up.
		const runs = loaded.length ? await pages[1].page.evaluate(() => import('sketch:real-tailwind').then(({ stats }) => stats.length)) : 0
		answer[name] = { differences, elements, loaded, runs }
		for (const { page } of pages) await page.context().close()
	}
} finally {
	await browser.close()
}
console.log(JSON.stringify(answer))
