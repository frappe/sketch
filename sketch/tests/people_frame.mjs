// Opens a public Prototype's frame as a Guest and reports every <img> on its first page, as one JSON document.
// `test_people.py` writes the Prototype, which draws faces and logos from `sketch:people`, and makes the assertions.
//
//   node people_frame.mjs <playwright entry> <host> <port> <frame path> [screenshot path]
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, framePath, shot] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const ORIGIN = `http://${host}:${port}`
const BOOT_MS = 60000
const answer = { errors: [], refused: [] }

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
try {
  const page = await browser.newPage({ viewport: { width: 800, height: 600 }, deviceScaleFactor: 2 })
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
  page.on('requestfailed', (r) => answer.refused.push(r.url()))
  // Anything off the site's own origin counts as a failure: the pictures must ship with the Runtime.
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === ORIGIN || route.request().url().startsWith('data:')
      ? route.continue()
      : route.abort('blockedbyclient'),
  )
  await page.goto(`${ORIGIN}${framePath}`, { waitUntil: 'load', timeout: BOOT_MS })
  await page.waitForFunction(() => window.__sketch, null, { timeout: BOOT_MS })
  answer.status = await page.evaluate(() => window.__sketch.status)
  await page.waitForFunction(() => [...document.images].every((img) => img.complete), null, { timeout: BOOT_MS })
  answer.images = await page.evaluate(() =>
    [...document.images].map((img) => ({ alt: img.alt, src: img.currentSrc, width: img.naturalWidth })),
  )
  if (shot) await page.screenshot({ path: shot })
} finally {
  await browser.close()
}
process.stdout.write(JSON.stringify(answer))
