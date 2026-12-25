// POST /prepare: the recording of one Prototype (runtime/prepared/), made in the page the app serves for it.
//
// That page runs Sketch's own compiler over the Prototype's files and never the files themselves. They are still a
// stranger's text, so the page gets the same closed browser a check gets, and the app looks at the answer before it
// keeps it (sketch/prepared.py).
import { CHECK_TIMEOUT_MS, restrictEgress } from './check-lib.mjs'

/**
 * Open the page and wait for its answer: `{ made_from, recording }`, or `{ skipped: why }`.
 *
 * `browser` must already carry the host-resolver rule for this URL. Never throws: every failure is a `skipped`.
 */
export async function prepare(browser, url, timeout = CHECK_TIMEOUT_MS) {
	const end = Date.now() + timeout
	const context = await browser.newContext()
	try {
		await restrictEgress(context, url)
		const page = await context.newPage()
		const response = await page.goto(url, { waitUntil: 'commit', timeout })
		if (response.status() !== 200) return { skipped: `its page answered HTTP ${response.status()}` }
		const answer = await page.waitForFunction(() => window.__sketchPrepared, null, { timeout: Math.max(1, end - Date.now()) })
		return JSON.parse(await answer.jsonValue())
	} catch (e) {
		return { skipped: String(e?.message || e).split('\n')[0] }
	} finally {
		await context.close()
	}
}
