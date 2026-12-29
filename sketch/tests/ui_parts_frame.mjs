// Uses the parts of `sketch:ui` and prints what was on screen.
// `test_ui_parts.py` writes the Prototype and makes the assertions.
//
//   node ui_parts_frame.mjs <playwright entry> <host> <port> <frame path>
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, host, port, framePath] = process.argv
const { chromium } = await import(pathToFileURL(playwrightEntry).href)
const answer = { errors: [] }
const url = `http://${host}:${port}${framePath}`

const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })
const open = async (route, width = 1200) => {
  const page = await browser.newPage({ viewport: { width, height: 900 } })
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
  await page.goto(`${url}#${route}`, { waitUntil: 'load', timeout: 60000 })
  await page.waitForFunction(() => window.__sketch, null, { timeout: 60000 })
  answer.status = await page.evaluate(() => window.__sketch.status)
  await page.waitForTimeout(400)
  return page
}

async function values() {
  const page = await open('/')
  const at = (name) => page.locator(`[data-test=${name}]`)
  answer.bar = await at('bar').locator('div.ms-auto button').allInnerTexts()
  await at('bar').locator('button', { hasText: 'By' }).click()
  answer.faces = await page.getByRole('option', { name: 'Mei Lin' }).locator('img').count()
  await page.keyboard.press('Escape')

  const names = () => at('sorted').locator('[data-slot=list-row]').evaluateAll((all) => all.map((el) => el.innerText.trim()[0]))
  answer.progress = await at('sorted').locator('[data-slot=list-row]').evaluateAll((all) => all.map((el) => el.innerText.trim().split('\n').pop()))
  for (const step of ['up', 'down']) {
    await at('sorted').getByText('Due', { exact: true }).click()
    await page.waitForTimeout(200)
    answer[step] = await names()
  }
  const heads = async (found) => (await found.allInnerTexts()).map((text) => text.trim().replace(/\s+/g, ' '))
  answer['table groups'] = await heads(at('table-groups').locator('button[aria-expanded]'))
  answer['row groups'] = await heads(at('row-groups').locator('h3'))

  const ticks = () => at('tasks').locator('input').evaluateAll((all) => all.map((el) => el.checked))
  await at('tasks').locator('input').first().click()
  answer.tasks = { ticked: await ticks() }
  for (const step of ['again', 'next']) {
    await at(step).click()
    answer.tasks[step] = await ticks()
  }
  await at('todo').locator('input').last().click()
  answer.todo = JSON.parse(await at('todo').locator('pre').innerText())

  answer.fields = await at('fields').locator('dd').allInnerTexts()
  answer.share = await at('share').locator('li span:last-child').allInnerTexts()
  answer.board = await at('board').evaluate((el) => el.querySelector('[data-off]')?.dataset.off ?? null)
  answer.accent = await page.evaluate(() => {
    const colour = (el) => getComputedStyle(el).getPropertyValue('--chart-sequential-2')
    return !!colour(document.querySelector('[data-accent]')) && colour(document.querySelector('[data-accent]')) !== colour(document.documentElement)
  })
}

async function links() {
  const page = await open('/links')
  const hash = () => page.evaluate(() => location.hash)
  await page.getByRole('button', { name: 'Remind' }).click()
  await page.getByText('Paid').click()
  for (const name of ['Order', 'Compare', 'Renew']) await page.getByRole('button', { name }).click()
  await page.getByText('Done', { exact: true }).click()
  answer.held = [await hash(), JSON.parse(await page.locator('[data-test=state]').innerText())]
  await page.getByText('Invoice 12').click()
  answer.opened = await hash()
}

async function week() {
  const page = await open('/week')
  answer.week = await page.evaluate(() => {
    const head = document.querySelector('.sticky').getBoundingClientRect()
    const columns = document.querySelector('.sticky').nextElementSibling.getBoundingClientRect()
    return Object.fromEntries([...document.querySelectorAll('button[data-dense]')].map((el) => {
      const box = el.getBoundingClientRect()
      return [el.innerText.split('\n')[0], box.top >= head.bottom && box.bottom <= columns.bottom]
    }))
  })
}

async function narrow() {
  const page = await open('/own')
  answer.strip = await page.locator('[data-test=strip] .grid > *').first().evaluate((el) => getComputedStyle(el).backgroundColor !== 'rgba(0, 0, 0, 0)')
  // A tab that hangs answers nothing, so the wait has an end.
  const hung = new Promise((done) => { setTimeout(done, 5000, 'hangs') })
  await page.evaluate(() => { location.hash = '#/narrow' })
  await page.waitForTimeout(500)
  answer.composer = await Promise.race([hung, page.evaluate(() => 'answers')])
  if (answer.composer === 'hangs') return
  answer.cut = await page.locator('[data-test=cut] > *').evaluateAll((all) => all.map((badge) => [...badge.querySelectorAll('span')].some((el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).textOverflow === 'ellipsis')))
  answer.remove = await page.locator('[data-test=file]').evaluate((el) => el.querySelector('button').getBoundingClientRect().right <= el.firstElementChild.getBoundingClientRect().right)
  answer.badge = await page.locator('[data-test=badge]').evaluate((box, long) => [...box.querySelectorAll('span')].filter((el) => el.innerText.trim() === long).every((el) => el.getBoundingClientRect().left > box.getBoundingClientRect().left), 'Waiting for the approval of the finance team')
}

async function tops() {
  for (const width of [1200, 390]) for (const [name, route] of [['fill', '/fill'], ['shop', '/shop/list'], ['order', '/shop/order']]) {
    const page = await open(route, width)
    const words = async (found) => (await found.allInnerTexts()).map((word) => word.trim())
    const titles = await words(page.getByRole('heading'))
    // The back link has a chevron. The links of the nav, and a phone's tabs, do not.
    const back = page.locator('a', { has: page.locator('[class*=chevron-left]') })
    answer[`${name} ${width}`] = { titles, words: [...titles, ...await words(page.getByRole('button', { name: /Add deal|Cancel order/ })), ...await words(back)].sort() }
    await page.close()
  }
}

// A phone, with touch: the menu, Search and Profile of an app with a sidebar.
async function phone() {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
  const page = await context.newPage()
  page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
  page.on('console', (m) => m.type() === 'error' && answer.errors.push(m.text().slice(0, 300)))
  const settle = () => page.waitForTimeout(500)
  const go = async (route) => {
    await page.goto(`${url}#${route}`, { waitUntil: 'load', timeout: 60000 })
    await page.reload()
    await page.waitForFunction(() => window.__sketch, null, { timeout: 60000 })
    await settle()
  }
  const hash = () => page.evaluate(() => location.hash)
  const sheets = () => page.getByRole('dialog').count()
  const words = async (found) => (await found.allInnerTexts()).map((text) => text.trim().replace(/\s+/g, ' '))
  const tab = (name) => page.locator(`[data-slot=mobile-nav-item][aria-label="${name}"]`)

  await go('/crm/deals')
  answer.tabs = await words(page.locator('[data-slot=mobile-nav-item]'))
  answer.toolbar = {}
  for (const name of ['few', 'many']) answer.toolbar[name] = await page.locator(`[data-test=${name}]`).evaluate((box) => {
    const line = box.querySelector('[data-slot=tab-buttons]').getBoundingClientRect(), tabs = [...box.querySelectorAll('[data-slot=tab-button]')]
    const sizes = tabs.map((el) => el.getBoundingClientRect().width)
    return {
      fills: line.width >= box.getBoundingClientRect().width - 1,
      equal: Math.max(...sizes) - Math.min(...sizes) < 1,
      cut: tabs.flatMap((el) => [...el.querySelectorAll('*')]).filter((el) => el.scrollWidth > el.clientWidth + 1 && el.clientWidth).length,
      scrolls: [...box.querySelectorAll('*')].some((el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX === 'auto'),
    }
  })

  const rows = page.getByRole('dialog').locator('nav > *')
  await page.getByRole('button', { name: 'deals, all pages' }).click()
  await settle()
  answer.menu = await words(rows)
  await page.getByRole('button', { name: /^Pinned/ }).click()
  await settle()
  answer['menu group'] = await words(rows)
  await rows.first().click()
  await settle()
  answer['menu picked'] = [await hash(), await sheets()]

  const touch = await context.newCDPSession(page)
  const press = async (name, ms, drift = 0) => {
    await go('/crm/deals')
    const box = await tab(name).boundingBox()
    const at = (dx) => [{ x: box.x + box.width / 2 + dx, y: box.y + box.height / 2 }]
    await touch.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) })
    if (drift) await touch.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(drift) })
    await page.waitForTimeout(ms)
    await touch.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await settle()
    return [await sheets(), await hash()]
  }
  answer.holds = { hold: await press('Deals', 700), tap: await press('Deals', 60), drag: await press('Deals', 700, 30), other: await press('People', 700) }

  await go('/crm/deals')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await settle()
  await page.keyboard.type('north')
  await page.waitForTimeout(200)
  answer.search = await words(page.getByRole('dialog').getByRole('link'))
  await page.keyboard.press('Enter')
  await settle()
  answer['search opened'] = await hash()

  await go('/crm/people')
  answer.back = {}
  for (const [name, button] of [['menu', 'deals, all pages'], ['search', 'Search']]) {
    await tab('Deals').click()
    await settle()
    await page.getByRole('button', { name: button, exact: true }).click()
    await settle()
    if (name === 'search') {
      await page.keyboard.type('peo')
      await page.waitForTimeout(200)
      answer['search page'] = await words(page.getByRole('dialog').getByRole('link'))
    }
    await page.goBack()
    await settle()
    answer.back[name] = [await hash(), await sheets()]
  }

  const names = (found) => found.evaluateAll((all) => all.map((el) => el.getAttribute('aria-label') ?? el.innerText.trim()))
  await go('/crm/calls')
  answer.scene = await names(page.locator('button:visible:not([data-slot=mobile-nav-item])'))
  await go('/solo')
  answer.solo = await names(page.locator('button:visible'))

  await go('/crm/deals')
  await tab('Profile').click()
  await settle()
  answer.profile = await words(page.locator('p:visible, [data-slot=list-row] span.truncate, button').filter({ hasText: /^(Mei Lin|Sales|Appearance|Settings|Log out)$/ }))
  await page.getByText('Settings', { exact: true }).click()
  await settle()
  const opened = await hash()
  await page.getByRole('link', { name: 'Back to Profile' }).click()
  await settle()
  answer['profile back'] = [opened, await tab('Profile').innerText(), await page.getByText('Log out').isVisible()]
  await go('/crm/deals')
  await tab('Profile').click()
  await settle()
  await tab('Deals').click()
  await settle()
  answer['profile left'] = [await hash(), await page.getByText('Log out').isVisible()]

  await go('/shop/list')
  answer.site = await words(page.locator('header').first().locator('a, button'))
  await context.close()
}

// The widths of a table's columns, in rem: with room, without enough, and with none.
async function widths() {
  const { tracks } = await import('../../runtime/ui/columns.ts')
  const columns = [{ key: 'title', label: 'Title' }, { key: 'note', label: 'Note' }, { key: 'total', label: 'Total', type: 'money' }, { key: 'own', label: 'Own', width: '120px' }]
  const rows = [{ title: 'x'.repeat(40), note: 'y'.repeat(20), total: '$1,250,000' }]
  const { onPhone } = await import('../../runtime/ui/columns.ts')
  const kept = (...types) => onPhone(types.map((type) => (typeof type === 'string' ? { key: type, type } : type)))?.key ?? null
  answer['phone column'] = [kept('date', 'money'), kept('money', 'progress'), kept('money', 'status'), kept('status', { key: 'due', phone: true }), kept('date', 'number')]
  answer.tracks = [undefined, 30, 5].map((room) => tracks(columns, rows, (c, r) => String(r[c.key] ?? ''), room))
}

try {
  await widths()
  await values()
  await links()
  await week()
  await tops()
  await phone()
  await narrow()
} finally {
  await browser.close()
}
process.stdout.write(JSON.stringify(answer))
