// Uses each filter of the `Toolbar` part and prints what was on screen.
// `test_filters.py` writes the Prototype and makes the assertions.
//
//   node filters_frame.mjs <playwright entry> <host> <port> <frame path>
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, framePath] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const answer = { errors: [], picked: {} }

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 700 } })
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  await page.goto(`http://${host}:${port}${framePath}`, { waitUntil: 'load', timeout: 60000 })
  await page.waitForFunction(() => window.__sketch, null, { timeout: 60000 })
  answer.status = await page.evaluate(() => window.__sketch.status)

  answer.edge = (await page.locator('[data-test=bar] div.ms-auto').innerText()).trim()
  const settle = () => page.waitForTimeout(400)
  const pick = async (step, trigger, option) => {
    await page.locator('[data-test=bar] button', { hasText: trigger }).click()
    await page.getByRole('option', { name: option }).click()
    await page.keyboard.press('Escape')
    await settle()
    answer.picked[step] = JSON.parse(await page.locator('[data-test=picked]').innerText())
  }
  await pick('one', 'Owner', 'Mei Lin')
  answer.face = await page.locator('[data-test=bar] button', { hasText: 'Mei Lin' }).locator('img').count()
  await page.locator('[data-test=bar] button', { hasText: 'Role' }).click()
  answer.search = await page.getByPlaceholder('Role').count()
  await page.keyboard.press('Escape')
  await settle()
  await pick('long', 'Role', 'Role 9')
  await pick('several', 'Skills', 'Vue')
  await pick('two', 'Vue', 'SQL')
  await pick('any', 'Mei Lin', 'Any owner')
} finally {
  await browser.close()
}
process.stdout.write(JSON.stringify(answer))
