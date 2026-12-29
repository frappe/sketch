// The owner's Viewer in Phone view, on a page that opens a bottom sheet and a dialog. `test_phone_bar_dims.py` writes the
// Prototype, reads the JSON this prints on stdout and makes the assertions.
//
//   node phone_bar_dims.mjs <playwright entry> <host> <port> <viewer path> <sid>
//
// The tint of the status bar and of the home bar: with nothing open, over the sheet, closed again, and over the dialog.
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, viewerPath, sid] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
// The sheet slides in, and the bars take 150 ms to change colour.
const SETTLE_MS = 1200

const answer = {}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
const context = await browser.newContext({ viewport: { width: 1280, height: 960 } })
await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])

try {
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 300)))

  await page.goto(`${ORIGIN}${viewerPath}?device=iphone-16#/`, { waitUntil: 'load', timeout: BOOT_MS })
  const frame = page.frameLocator('[data-phone-stage] iframe')
  const tint = (edge) => page.locator(`[data-bar-tint="${edge}"]`).evaluate((el) => getComputedStyle(el).backgroundColor)
  const bars = async () => ({ top: await tint('top'), bottom: await tint('bottom') })
  const open = async (name) => {
    await frame.getByRole('button', { name }).click()
    await frame.getByRole('dialog').waitFor({ timeout: BOOT_MS })
    await sleep(SETTLE_MS)
  }
  const close = async () => {
    await frame.getByRole('dialog').press('Escape')
    await frame.getByRole('dialog').waitFor({ state: 'detached', timeout: BOOT_MS })
    await sleep(SETTLE_MS)
  }

  await frame.getByRole('button', { name: 'Open sheet' }).waitFor({ timeout: BOOT_MS })
  await sleep(SETTLE_MS)
  answer.closed = await bars()
  await open('Open sheet')
  answer.sheet = await bars()
  await close()
  answer.closedAgain = await bars()
  await open('Open dialog')
  answer.dialog = await bars()
  answer.errors = errors
} finally {
  await context.close()
  await browser.close()
}

process.stdout.write(JSON.stringify(answer))
