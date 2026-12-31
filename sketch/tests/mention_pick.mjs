// Somebody picked from the @ list with a press, in a comment. `test_mention_pick.py` makes the people and the prototype,
// reads the JSON this prints on stdout and makes the assertions.
//
//   node mention_pick.mjs <playwright entry> <setup, as JSON>
//
// In Chromium and in WebKit (when it is installed), with a mouse on a desktop and a thumb on a phone.
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const setup = JSON.parse(setupJson)
const engines = await import(pathToFileURL(playwrightEntry).href)
// The site's name is not in a hosts file; Chromium can be told where it is, WebKit resolves `.localhost` itself.
const origin = `http://${setup.host}:${setup.port}`
const answer = {}
const installed = existsSync(engines.webkit.executablePath()) ? ['chromium', 'webkit'] : ['chromium']
const still = (page) => page.waitForTimeout(500)

for (const name of installed) {
	const args = name === 'chromium' ? [`--host-resolver-rules=MAP ${setup.host} 127.0.0.1`] : []
	const browser = await engines[name].launch({ args })
	try {
		for (const width of [1440, 390]) {
			const thumb = width < 1000
			const context = await browser.newContext({ viewport: { width, height: 844 }, hasTouch: thumb, isMobile: thumb })
			context.setDefaultTimeout(20000)
			await context.addCookies([{ name: 'sid', value: setup.sid, url: origin }])
			const page = await context.newPage()
			const press = (on) => (thumb ? on.tap() : on.click())
			const pressAt = (x, y) => (thumb ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
			await page.goto(origin + setup.path, { waitUntil: 'load' })
			await page.frameLocator('iframe').first().getByText('Approve leave').waitFor()
			await press(page.getByRole('button', { name: 'Annotate', exact: true }))
			await still(page)
			await press(page.locator('[data-annotate-bar]').getByRole('radio', { name: /^Comment/ }))
			await still(page)
			const at = await page.frameLocator('iframe').first().getByText('Approve leave').boundingBox()
			await pressAt(at.x + 20, at.y + at.height / 2)
			const words = page.getByPlaceholder('Add a comment…')
			await words.waitFor()
			await press(words)
			await page.keyboard.type('Ask @')
			const option = page.getByRole('option').first()
			await option.waitFor()
			await still(page)
			const box = await option.boundingBox()
			await pressAt(box.x + 60, box.y + box.height / 2)
			await still(page)
			const seen = { list: await page.getByRole('option').count(), words: (await words.count()) ? await words.inputValue() : null }
			// The caret is after the name, so the sentence goes on.
			if (seen.words !== null) {
				await page.keyboard.type('first')
				seen.after = await words.inputValue()
			}
			answer[`${name}-${width}`] = seen
			await context.close()
		}
	} catch (e) {
		answer.fatal = String(e.stack ?? e).slice(0, 3000)
	} finally {
		await browser.close()
	}
}

process.stdout.write(JSON.stringify(answer))
