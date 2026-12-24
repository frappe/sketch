// Uses the `Chat` part of a public Prototype as a Guest would, and prints what was on screen after each step as JSON.
// `test_chat.py` writes the Prototype and makes the assertions.
//
//   node chat_frame.mjs <playwright entry> <host> <port> <frame path>
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, framePath] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const answer = { errors: [], seen: {} }

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
try {
  const page = await browser.newPage({ viewport: { width: 1000, height: 800 } })
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
  await page.goto(`http://${host}:${port}${framePath}`, { waitUntil: 'load', timeout: 60000 })
  await page.waitForFunction(() => window.__sketch, null, { timeout: 60000 })
  answer.status = await page.evaluate(() => window.__sketch.status)

  const button = (name) => page.getByRole('button', { name, exact: true })
  const see = async (step) => { answer.seen[step] = await page.evaluate(() => document.body.innerText.replace(/\s+/g, ' ')) }
  const ask = async (text) => { await page.locator('textarea').fill(text); await page.keyboard.press('Enter') }

  await see('empty')
  await ask('Which are late?')
  await button('Stop').waitFor()
  await see('thinking')
  await button('Stop').click()
  await page.getByText('Stopped after').waitFor()
  await see('stopped')

  await ask('And now?')
  await button('Copy').waitFor({ timeout: 20000 })
  await see('answered')
  answer.links = await page.locator('a[aria-label^="Source:"]').evaluateAll((all) => all.map((a) => a.getAttribute('href')))

  // Words selected in the answer go to the composer, and with the next message.
  const remove = page.getByRole('button', { name: 'Remove quote' })
  const quote = async (css) => {
    await page.evaluate((css) => getSelection().selectAllChildren([...document.querySelectorAll(css)].at(-1)), css)
    await button('Reply').click()
  }
  await quote('p[data-said]')
  await quote('div[data-said] p:first-of-type')
  await quote('div[data-said] p:last-of-type')
  await remove.nth(2).waitFor()
  await remove.first().click()
  answer.typing = await page.evaluate(() => document.activeElement.tagName)
  await ask('Do it')
  await button('Copy').nth(1).waitFor({ timeout: 20000 })
  await see('replied')
  answer.quotes = await page.locator('blockquote').allInnerTexts()

  // A new chat, started while a reply is still being written.
  await ask('Again?')
  await button('Stop').waitFor()
  await button('New chat').click()
  await button('Send').waitFor()
  await see('new')

  await page.emulateMedia({ reducedMotion: 'reduce' })
  await ask('At once?')
  await button('Copy').waitFor({ timeout: 20000 })
  answer.moving = await page.evaluate(() => document.getAnimations().filter((a) => a.animationName?.startsWith('ui-')).length)

  // The compact composer: one line, then the height the text needs, then one line again.
  await page.goto(page.url().split('#')[0] + '#/small')
  const small = page.locator('textarea')
  await small.waitFor()
  answer.heights = []
  for (const text of ['', 'Short', 'A long question that goes on. '.repeat(12), 'Short']) {
    await small.fill(text)
    await page.waitForTimeout(150)
    answer.heights.push(await page.locator('#small').evaluate((el) => el.offsetHeight))
  }
} finally {
  await browser.close()
}
process.stdout.write(JSON.stringify(answer))
