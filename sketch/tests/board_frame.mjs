// Moves and opens cards on the `Board` part of a public Prototype, and prints what was on screen after each step as JSON.
// `test_board.py` writes the Prototype and makes the assertions.
//
//   node board_frame.mjs <playwright entry> <host> <port> <frame path> [folder for pictures]
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, framePath, pictures] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const answer = { errors: [], columns: {} }

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 700 } })
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
  await page.goto(`http://${host}:${port}${framePath}`, { waitUntil: 'load', timeout: 60000 })
  await page.waitForFunction(() => window.__sketch, null, { timeout: 60000 })
  answer.status = await page.evaluate(() => window.__sketch.status)

  const card = (name) => page.locator('[data-slot="kanban-card"]:not(.kanban-leave-active)', { hasText: name })
  const column = (label) => page.locator(`[data-slot="kanban-column"][aria-label="${label}"]`)
  const see = async (step) => {
    await page.waitForTimeout(500)
    answer.columns[step] = await page.locator('[data-slot="kanban-column"]').evaluateAll((all) => all.map((c) => [...c.querySelectorAll('[data-slot="kanban-card"]:not(.kanban-leave-active)')].map((el) => el.innerText.split('\n')[0].trim())))
  }
  const picture = (name) => pictures && page.screenshot({ path: `${pictures}/${name}.png` })

  await see('start')
  answer.width = await column('New').evaluate((el) => el.offsetWidth)
  await picture('start')

  // By mouse, onto the head of the second column. Picking a card up by its name must not open it.
  const from = await card('Kite Studio').boundingBox()
  const to = await column('Won').boundingBox()
  await page.mouse.move(from.x + 60, from.y + 20)
  await page.mouse.down()
  await page.mouse.move(to.x + 100, to.y + 55, { steps: 12 })
  await page.waitForTimeout(300)
  await picture('held')
  await page.mouse.up()
  await see('dragged')

  // By keyboard, back again.
  await card('Kite Studio').focus()
  for (const key of ['Space', 'ArrowLeft', 'Space']) { await page.keyboard.press(key); await page.waitForTimeout(100) }
  await see('keyed')
  answer.stayed = page.url().endsWith('#/')

  await page.getByRole('button', { name: 'Add to New' }).click()
  await see('added')

  await card('Oakfield').click()
  await page.getByText('Deal 2').waitFor({ timeout: 5000 })
  answer.opened = page.url().split('#')[1]
} finally {
  await browser.close()
}
process.stdout.write(JSON.stringify(answer))
