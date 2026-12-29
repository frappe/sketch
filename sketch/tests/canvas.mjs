// The Canvas in a real browser. `test_canvas.py` writes the Prototype and its recording, reads the JSON this prints on
// stdout and makes the assertions.
//
//   node canvas.mjs <playwright entry> <json: host, port, viewer, slug, name, sids, csrf, shots>
import { existsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, about] = process.argv
const { chromium, webkit } = await import(pathToFileURL(playwrightEntry).href)
const { host, port, viewer, slug, name, sids, csrf, shots } = JSON.parse(about)

const ORIGIN = `http://${host}:${port}`
const mapFiles = viewer.replace('/u/', '/m/')
const BOOT_MS = 60000
const SETTLE_MS = 600
const HOME = 'src/pages/Home.vue'
const SPEND = '&view=variants&pick=var:spend-summary-xof4'
const tileOf = (option) => `[data-tile-id="var:spend-summary-xof4:${option}"]`

const answer = { errors: [], links: {}, menus: {}, tools: {} }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function visit(who) {
	const context = await browser.newContext({ viewport: { width: 1280, height: 800 } })
	if (sids[who]) await context.addCookies([{ name: 'sid', value: sids[who], url: ORIGIN }])
	const page = await context.newPage()
	page.on('pageerror', (e) => answer.errors.push(`${who}: ${String(e).slice(0, 300)}`))
	return page
}
// A page of its own each time: a hash alone would not load it.
async function go(page, rest) {
	await page.goto('about:blank')
	await page.goto(`${ORIGIN}${viewer}${rest}`, { waitUntil: 'load', timeout: BOOT_MS })
}
const onCanvas = (page) => page.locator('[data-tile-id]').first().waitFor({ timeout: BOOT_MS })
async function canvas(page, query = '') {
	await go(page, `?map=1${query}`)
	await onCanvas(page)
	await sleep(SETTLE_MS)
}
const onPrototype = (page) => page.getByRole('link', { name: 'Canvas' }).waitFor({ timeout: BOOT_MS })
async function place(page) {
	await onCanvas(page)
	await sleep(SETTLE_MS)
	const q = new URL(page.url()).searchParams
	return ['view', 'pick', 'at'].map((key) => q.get(key))
}
const back = (page) => page.getByRole('link', { name: 'Back to prototype' }).first().getAttribute('href')
const tiles = (page) => page.locator('[data-tile-id^="var:spend-summary-xof4:"]').evaluateAll((all) => all.map((t) => t.getAttribute('data-tile-id').split(':')[2]).map((w) => w[0].toUpperCase() + w.slice(1)))
const isDefault = (page) => page.locator('[data-tile-id^="var:spend-summary-xof4:"]:has-text("Default")').evaluateAll((all) => all.map((t) => t.getAttribute('data-tile-id').split(':')[2]).map((w) => w[0].toUpperCase() + w.slice(1)))
async function source(page) {
	const r = await page.request.get(`${ORIGIN}/api/method/sketch.api.read_prototype_file?slug=${slug}&path=${encodeURIComponent(HOME)}`)
	return (await r.json()).message?.content ?? ''
}
async function call(page, method, fields = {}) {
	const r = await page.request.post(`${ORIGIN}/api/method/sketch.viewer_api.${method}`, { form: { name, ...fields }, headers: { 'X-Frappe-CSRF-Token': csrf } })
	return (await r.json()).message
}
async function menu(page, option, tile = tileOf(option)) {
	await page.locator(tile).click({ button: 'right' })
	await page.locator('[role="menu"]').first().waitFor({ timeout: 10000 })
	await sleep(400) // an item acts only on a press 300 ms after the menu opened
	return (await page.locator('[role="menuitem"]').allInnerTexts()).map((t) => t.split('\n')[0].trim())
}
const choose = (page, item) => page.getByRole('menuitem', { name: item }).click()
const said = (page, words) => page.locator('[data-sonner-toast]', { hasText: words }).first().waitFor({ timeout: 20000 })
async function undo(page, words, after) {
	await page.locator('[data-sonner-toast]', { hasText: words }).getByRole('button', { name: 'Undo' }).click()
	await said(page, after)
	await sleep(SETTLE_MS)
}
async function question(page) {
	const dialog = page.getByRole('dialog')
	await dialog.waitFor({ timeout: 10000 })
	await sleep(300)
	return {
		title: (await dialog.locator('h3').textContent()).trim(),
		words: (await dialog.innerText()).replace(/\s+/g, ' '),
		focused: await page.evaluate(() => document.activeElement?.textContent.trim() ?? ''),
	}
}

try {
	const owner = await visit('owner')

	// ---- The ways in. The canvas was once drawn over the prototype, and its links are in chats and mails.
	for (const [key, hash] of Object.entries({
		set: '#/two?canvas=set:two/layout',
		option: '#/?canvas=opt:home/spend-summary/bars',
		page: '#/?canvas=page:/leads',
	})) {
		await go(owner, hash)
		answer.links[key] = await place(owner)
	}
	await go(owner, '#/two')
	await onPrototype(owner)
	await owner.evaluate(() => (location.hash = '#/two?canvas=set:two/layout'))
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	answer.links.typed = await place(owner)

	for (const [key, hash] of Object.entries({ demo: '#/', demoStates: '#/leads' })) {
		await go(owner, hash)
		await onPrototype(owner)
		await owner.getByRole('button', { name: 'Demo' }).click()
		await owner.screenshot({ path: `${shots}/${key}.png` })
		await owner.getByRole('button', { name: 'Open canvas' }).click()
		await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
		answer.links[key] = await place(owner)
	}
	await go(owner, '#/two')
	await onPrototype(owner)
	await owner.getByRole('link', { name: 'Canvas' }).click()
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	answer.links.pill = await place(owner)
	answer.pillBack = await back(owner)

	// ---- The canvas opens round the screen it was opened from. The window is too small for this map to be shown whole.
	answer.openedAt = {}
	await owner.setViewportSize({ width: 800, height: 800 })
	for (const [screen, hash] of Object.entries({ home: '#/', two: '#/two', leads: '#/leads' })) {
		await go(owner, hash)
		await onPrototype(owner)
		await owner.getByRole('link', { name: 'Canvas' }).click()
		await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
		await onCanvas(owner)
		await sleep(SETTLE_MS)
		const { x, y, width, height } = await owner.locator(`[data-tile-id="${screen}"]`).boundingBox()
		answer.openedAt[screen] = { x: Math.round(x + width / 2), y: Math.round(y + height / 2), top: Math.round(y), width: Math.round(width) }
		await owner.screenshot({ path: `${shots}/opened-at-${screen}.png` })
	}
	await owner.setViewportSize({ width: 1280, height: 800 })

	// ---- A comment on an option, and the way back to it
	await canvas(owner, SPEND)
	const [bars, timeline] = await Promise.all(['bars', 'timeline'].map((o) => owner.locator(tileOf(o)).boundingBox()))
	answer.tree = {
		under: timeline.y > bars.y + bars.height && Math.abs(timeline.x - bars.x) < 2,
		line: await owner.locator('svg:has(> path.text-ink-gray-3) > path').count(),
	}
	await owner.locator(tileOf('bars')).click()
	answer.back = await back(owner)
	await owner.keyboard.press('Escape')
	await owner.getByRole('button', { name: 'Comment', exact: true }).click()
	await owner.locator(tileOf('bars')).click()
	await sleep(400)
	await owner.keyboard.type('Too busy for a summary')
	await owner.keyboard.press('Meta+Enter')
	await sleep(1500)
	await owner.screenshot({ path: `${shots}/comment.png` })
	answer.thread = (await call(owner, 'comments_list')).threads[0]
	// From the prototype's own page, as a mail or a badge has it.
	await go(owner, `?comment=${answer.thread.id}`)
	await owner.waitForURL(/map=1/, { timeout: BOOT_MS })
	const box = owner.getByRole('dialog').filter({ hasText: 'Too busy' }).or(owner.locator('[data-comment-box]')).first()
	await box.waitFor({ timeout: BOOT_MS }).catch(() => {})
	answer.commentLink = { place: await place(owner), box: (await box.count()) ? await box.innerText() : '' }
	await owner.screenshot({ path: `${shots}/comment-link.png` })

	// ---- Comments whose tile the recording does not have: a flow it could not play, a step that was renamed, an option
	const on = ({ route = '/', ...tile }) => ({ ...answer.thread.anchor, route, target: undefined, tile: { ...answer.thread.anchor.tile, ...tile } })
	const left = {}
	for (const [text, tile] of Object.entries({
		'On a flow that is not there': { kind: 'step', view: 'step-0', group: 'Start', groupKey: 'start', option: 'Begin', optionLabel: 'Begin' },
		'On a step with another name': { kind: 'step', view: 'step-1', group: 'Go', groupKey: 'go', option: 'Second', optionLabel: 'Second' },
		'On an option that has gone': { option: 'pie', optionLabel: 'Pie' },
		// The set is on more pages than the one it is recorded on.
		'On an option seen on another page': { route: '/leads' },
		'On its state seen on another page': { route: '/leads', kind: 'state', group: 'Data', groupKey: 'data@spend-summary-totals', option: 'Empty', optionLabel: 'Empty' },
		// The set of that name on this page has no such state, and the one on the first page has.
		'On a state only its namesake has': { route: '/two', kind: 'state', group: 'Data', groupKey: 'data@layout-roomy', option: 'Empty', optionLabel: 'Empty' },
	}))
		left[text] = (await call(owner, 'comment_add', { anchor: JSON.stringify(on(tile)), text })).id
	const comments = owner.getByRole('button', { name: /^Comments/ })
	answer.unknown = {}
	for (const text of Object.keys(left).slice(0, 2)) {
		await canvas(owner)
		await comments.click()
		const row = owner.getByRole('button').filter({ hasText: text })
		await row.first().waitFor({ timeout: 10000 })
		answer.unknown.count = await owner.getByText(/^Comments · /).innerText()
		answer.unknown.gone = await owner.getByText('On an option that has gone').count()
		await row.first().click()
		await sleep(SETTLE_MS)
		answer.unknown[text] = { place: await place(owner), open: await owner.locator('[data-comment-popover]', { hasText: text }).count(), pins: await owner.locator('[data-annotate-pin]').count() }
	}
	await owner.screenshot({ path: `${shots}/unknown-step.png` })
	await canvas(owner)
	await comments.click()
	await owner.getByText('On an option seen on another page').first().waitFor({ timeout: 10000 })
	answer.elsewhere = []
	for (const text of Object.keys(left)) if (await owner.getByText(text).count()) answer.elsewhere.push(text)
	for (const comment of Object.values(left)) await call(owner, 'comment_delete', { comment })

	// ---- Options with sizes of their own
	const PANEL = '&view=variants&pick=var:panel-p4rt'
	const panel = (option) => `[data-tile-id="var:panel-p4rt:${option}"]`
	const sizes = () =>
		owner.locator('[data-tile-id^="var:panel-p4rt:"]').evaluateAll((all) =>
			Object.fromEntries(
				all.map((tile) => {
					const page = tile.querySelector('[data-page]')
					const { x, y, width: w, height: h } = page.getBoundingClientRect()
					const k = w / page.offsetWidth
					const css = getComputedStyle(page)
					const edge = getComputedStyle(tile.querySelector('[aria-hidden=true] > [style*=box-shadow]')).color !== 'rgba(0, 0, 0, 0)'
					const corners = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map((c) => parseFloat(css[`border${c}Radius`]) * k)
					const name = tile.querySelector('.items-center').getBoundingClientRect().width
					return [tile.dataset.tileId.split(':')[2], { x, y, w, h, edge, name, corners }]
				}),
			),
		)
	await canvas(owner, '&view=variants')
	const inOverview = await sizes()
	await canvas(owner, PANEL)
	answer.fitted = { overview: inOverview, open: await sizes(), keys: [] }
	await owner.screenshot({ path: `${shots}/fitted.png` })
	await owner.locator(panel('big')).click()
	for (const key of ['ArrowRight', 'ArrowLeft', 'ArrowDown']) {
		await owner.keyboard.press(key)
		await sleep(SETTLE_MS)
		answer.fitted.keys.push((await place(owner))[2].split(':')[2])
	}
	await owner.locator(panel('big')).click()
	await owner.locator(panel('small')).click({ modifiers: ['Shift'] })
	await owner.getByRole('button', { name: 'Compare' }).click()
	await sleep(SETTLE_MS)
	await owner.screenshot({ path: `${shots}/fitted-compare.png` })
	answer.fitted.compared = await owner.locator('[data-compare-page]').evaluateAll((all) => all.map((e) => e.getBoundingClientRect()).map(({ y, width }) => ({ y, w: width })))
	await owner.keyboard.press('Escape')
	// The largest is deleted, and a newer recording has only the others.
	const state = await (await owner.request.get(`${ORIGIN}${mapFiles}/state.json`)).json()
	await owner.route('**/state.json', (route) => route.fulfill({ json: { ...state, state: 'fresh', stamp: '9', recording: false } }))
	await owner.route('**/9/map.json', async (route) => {
		const map = await (await owner.request.get(`${ORIGIN}${mapFiles}/${state.stamp}/map.json`)).json()
		const set = map.sets.find((s) => s.id === 'var:panel-p4rt')
		Object.assign(set, { part: [560, 360, 160, 80], options: set.options.filter((o) => o.value !== 'big') })
		await route.fulfill({ json: map })
	})
	await owner.evaluate(() => window.dispatchEvent(new Event('focus')))
	await owner.locator(panel('big')).waitFor({ state: 'detached', timeout: 10000 })
	await sleep(SETTLE_MS)
	answer.fitted.without = await sizes()
	await owner.unrouteAll()
	const pinOn = (tile) =>
		owner.evaluate((tile) => {
			const [r, on] = [document.querySelector(`${tile} [data-page]`).getBoundingClientRect(), document.querySelector('[data-annotate-pin]').parentElement.getBoundingClientRect()]
			return { x: (on.left - r.left) / r.width, y: (on.top - r.top) / r.height }
		}, tile)
	await canvas(owner, PANEL)
	await owner.getByRole('button', { name: 'Comment', exact: true }).click()
	await owner.locator(`${panel('big')} [data-page]`).click()
	await sleep(400)
	await owner.keyboard.type('Larger button')
	await owner.keyboard.press('Meta+Enter')
	await sleep(1500)
	const onBig = (await call(owner, 'comments_list')).threads.find((t) => t.anchor.tile.option === 'big')
	answer.fitted.target = onBig.anchor.target?.text
	// A comment opened on its own has the only pin.
	const alone = async (id, set, tile) => {
		await canvas(owner, `${set}&comment=${id}`)
		await owner.locator('[data-annotate-pin]').first().waitFor({ timeout: 10000 })
		await sleep(SETTLE_MS)
		return pinOn(tile)
	}
	answer.fitted.pin = await alone(onBig.id, PANEL, panel('big'))
	await call(owner, 'comment_delete', { comment: onBig.id })
	// One on the left of two buttons alike, from a recording that had them 40px higher and at another place in the page.
	const EDITS = '&view=variants&pick=var:edits-e2e2'
	const small = '[data-tile-id="var:edits-e2e2:small"]'
	await canvas(owner, EDITS)
	await owner.getByRole('button', { name: 'Comment', exact: true }).click()
	const card = await owner.locator(`${small} [data-page]`).boundingBox()
	await owner.mouse.click(card.x + card.width / 4, card.y + (card.height * 115) / 300)
	await sleep(400)
	await owner.keyboard.type('Another word')
	await owner.keyboard.press('Meta+Enter')
	await sleep(1500)
	const { id, anchor } = (await call(owner, 'comments_list')).threads.find((t) => t.anchor.tile.option === 'small')
	await call(owner, 'comment_delete', { comment: id })
	const higher = { ...anchor, offset: { x: 75 / 300, y: 75 / 300 }, target: { ...anchor.target, selector: ':nth-child(9)' } }
	const moved = (await call(owner, 'comment_add', { anchor: JSON.stringify(higher), text: 'From before' })).id
	answer.fitted.moved = await alone(moved, EDITS, small)
	await owner.screenshot({ path: `${shots}/fitted-pin.png` })
	await call(owner, 'comment_delete', { comment: moved })

	// ---- Where it opens when its styles come long after its script, in WebKit too where it is installed
	answer.opens = {}
	for (const engine of ['chromium', 'webkit']) {
		if (engine === 'webkit' && !existsSync(webkit.executablePath())) continue
		const other = engine === 'chromium' ? browser : await webkit.launch()
		for (const late of [0, 1500]) {
			const context = await other.newContext({ viewport: { width: 1280, height: 800 } })
			const page = await context.newPage()
			await page.route(/\.css(\?|$)/, async (route) => (await sleep(late), route.continue().catch(() => {})))
			for (const query of ['', '&view=variants', PANEL]) {
				await page.goto(`${ORIGIN}${viewer}?map=1${query}`, { waitUntil: 'load', timeout: BOOT_MS })
				await onCanvas(page)
				await sleep(SETTLE_MS)
				const at = await page.locator('[data-tile-id]').first().boundingBox()
				;((answer.opens[engine] ??= {})[query] ??= []).push({ ...at, zoom: await page.getByText(/^\d+%$/).first().innerText() })
			}
			await context.close()
		}
		if (other !== browser) await other.close()
	}

	// ---- A note on an option
	await canvas(owner, '&view=variants&pick=var:layout-ijc3')
	await owner.getByRole('button', { name: 'Note', exact: true }).click()
	const roomy = '[data-tile-id="var:layout-ijc3:roomy"]'
	const inPage = (page, of) =>
		page.evaluate(
			([tile, of]) => {
				const [r, on] = [document.querySelector(`${tile} [data-page]`).getBoundingClientRect(), document.querySelector(of)?.getBoundingClientRect()]
				return on ? { x: (on.left - r.left) / r.width, y: (on.top - r.top) / r.height, w: on.width / r.width, h: on.height / r.height } : null
			},
			[roomy, of],
		)
	await owner.locator(`${roomy} [data-page]`).hover()
	await owner.locator('[data-aim]').waitFor({ timeout: 5000 }).catch(() => {})
	answer.aim = await inPage(owner, '[data-aim]')
	await owner.locator(`${roomy} [data-page]`).click()
	await sleep(400)
	await owner.screenshot({ path: `${shots}/note.png` })
	await owner.keyboard.type('Shorter rows please')
	await owner.keyboard.press('Meta+Enter')
	await sleep(2000)
	const written = (await call(owner, 'load_annotations')).annotations
	answer.notes = written.notes
	answer.notePrompt = written.prompt

	// A pin is on its element, wherever a later recording has it.
	const pinned = async () => {
		await canvas(owner, '&view=variants&pick=var:layout-ijc3')
		await owner.getByRole('button', { name: 'Note', exact: true }).click()
		await owner.locator('[data-annotate-pin]').waitFor({ timeout: 10000 })
		await sleep(SETTLE_MS)
		return owner.evaluate((tile) => {
			const [r, on] = [document.querySelector(`${tile} [data-page]`).getBoundingClientRect(), document.querySelector('[data-annotate-pin]').parentElement.getBoundingClientRect()]
			return { x: (on.left - r.left) / r.width, y: (on.top - r.top) / r.height }
		}, roomy)
	}
	answer.pin = { before: await pinned() }
	await owner.route('**/elements.gz', (route) => route.fulfill({ json: { 0: [['0.3', 80, 40, 160, 80, 'button', 'Save', ''], ['0.0.1', 560, 360, 160, 80, 'button', 'Cancel', '']] } }))
	answer.pin.after = await pinned()
	await owner.unroute('**/elements.gz')

	// Words that are not saved are kept, whatever closed the box: a new note as a draft pin, a change to a saved one on its pin.
	await canvas(owner, '&view=variants&pick=var:layout-ijc3')
	const tool = (label) => owner.getByRole('toolbar', { name: 'Tools' }).getByRole('button', { name: label, exact: true }).click()
	const rail = (label) => owner.locator('[data-slot=sidebar-rail]').getByRole('button', { name: label }).click()
	const pin = (label) => owner.getByRole('button', { name: label, exact: true })
	const typed = owner.locator('[data-note-popover] textarea')
	const there = async (label) => {
		await sleep(SETTLE_MS)
		return [await pin(label).count(), await typed.count()]
	}
	const reopened = async (label) => {
		await pin(label).click()
		await sleep(400)
		return typed.inputValue()
	}
	const HALF = 'Draft note: Half a thought'
	const MORE = 'Draft note: Shorter rows please and wider'
	answer.drafts = {}
	await tool('Note')
	await owner.locator('[data-tile-id="var:layout-ijc3:compact"] [data-page]').click()
	await owner.keyboard.type('Half a thought')
	await rail('Screens')
	await sleep(SETTLE_MS)
	await rail('Variants')
	answer.drafts.view = await there(HALF)
	await owner.screenshot({ path: `${shots}/draft-note.png` })
	answer.drafts.words = await reopened(HALF)
	await tool('Select')
	await tool('Note')
	answer.drafts.tool = await there(HALF)
	await reopened('Note 1: Shorter rows please')
	await owner.keyboard.type(' and wider')
	await tool('Select')
	await tool('Note')
	answer.drafts.edit = await there(MORE)
	await owner.screenshot({ path: `${shots}/draft-edit.png` })
	answer.drafts.edited = await reopened(MORE)
	await owner.getByRole('button', { name: 'Cancel', exact: true }).click()
	answer.drafts.cancelled = await there('Note 1: Shorter rows please')
	// The agent clears the notes while one is being changed: what was typed is a draft in its place, and saved as a new note.
	await reopened('Note 1: Shorter rows please')
	await owner.keyboard.type(' and wider')
	const cleared = async (route) => {
		const answered = await (await route.fetch()).json()
		answered.message.epoch += 1
		answered.message.annotations = { ...answered.message.annotations, notes: [] }
		await route.fulfill({ json: answered })
	}
	await owner.route('**/*load_annotations', cleared)
	await owner.evaluate(() => window.dispatchEvent(new Event('focus')))
	await sleep(SETTLE_MS)
	await owner.unroute('**/*load_annotations')
	await tool('Select')
	await tool('Note')
	answer.drafts.cleared = [...(await there(MORE)), await reopened(MORE)]
	await canvas(owner, '&view=variants&pick=var:layout-ijc3')
	await tool('Note')
	await owner.locator('[data-tile-id="var:layout-ijc3:compact"] [data-page]').click()
	await owner.keyboard.type('Half a thought')
	await tool('Select')
	await tool('Note')
	await reopened(HALF)
	await owner.keyboard.press('Meta+Enter')
	answer.drafts.sent = await there('Note 2: Half a thought')
	await reopened('Note 2: Half a thought')
	await owner.getByRole('button', { name: 'Delete note' }).click()
	await sleep(2000)

	// ---- A tweak for the agent: listed on the canvas, and opened on the live page it was made on
	const saved = (await call(owner, 'load_annotations'))
	const tweak = { id: 'tw1', route: '/two', selector: 'p', component: '', file: 'src/pages/Two.vue', path: [], kind: '', element: 'p', text: 'compact here', viewport: '1280x800', original: { classes: [], props: {} }, classes: ['text-ink-red-7'], props: {} }
	await call(owner, 'save_annotations', { data: JSON.stringify({ ...saved.annotations, tweaks: [tweak], prompt: '' }), epoch: String(saved.epoch ?? 0) })
	await canvas(owner)
	await owner.getByRole('button', { name: /^Tweaks/ }).click()
	await sleep(400)
	answer.tweaks = { list: (await owner.getByRole('region', { name: 'Two' }).innerText()).replace(/\s+/g, ' ') }
	await owner.screenshot({ path: `${shots}/tweaks.png` })
	await owner.getByText('compact here').click()
	await owner.waitForURL((u) => !u.searchParams.has('map') && !u.searchParams.has('tweak'), { timeout: BOOT_MS })
	// Its element is selected, with the panel beside it.
	await owner.getByText('Padding and gap').waitFor({ timeout: BOOT_MS })
	answer.tweaks.opened = new URL(owner.url()).hash

	// ---- The enlarged steps of a flow: the control that glows goes on
	await canvas(owner, '&view=flows')
	await owner.locator('[data-tile-id="step-0"]').dblclick()
	answer.glow = []
	for (let i = 0; i < 3; i++) {
		await sleep(700)
		answer.glow.push(await owner.getByRole('dialog').getAttribute('aria-label'))
		// Without its still the page is its picture, and the glow is placed on that.
		if (i === 1)
			answer.round = await owner.evaluate(() => {
				const box = (e) => e.getBoundingClientRect()
				const [page, glow] = [box(document.querySelector('[role=dialog] img')), box(document.querySelector('.next-glow'))]
				const k = page.width / 1280
				return { gaps: [page.left + 40 * k - glow.left, page.top + 40 * k - glow.top, glow.right - page.left - 160 * k, glow.bottom - page.top - 72 * k], page: [page.left, page.top, page.width, page.height] }
			})
		if (i < 2) await owner.getByRole('button', { name: /^Next: / }).click()
	}
	await owner.keyboard.press('Escape')

	// ---- An enlarged option is the prototype's own page, unless something has to be pressed first
	const enlarged = async (option) => {
		await canvas(owner, SPEND)
		await owner.locator(tileOf(option)).dblclick()
		const live = owner.getByText('Live', { exact: true })
		const is = await live.waitFor({ timeout: option === 'bars' ? BOOT_MS : 4000 }).then(() => true, () => false)
		const words = is ? await owner.frameLocator('[role=dialog] iframe').locator('#app').innerText() : ''
		await owner.screenshot({ path: `${shots}/live-${option}.png` })
		return { is, words: words.trim(), frames: await owner.locator('iframe').count() }
	}
	answer.live = { bars: await enlarged('bars'), table: await enlarged('table') }
	await owner.locator('[role=dialog]').press('Escape')

	// ---- A set that is only left in the code
	await canvas(owner, '&view=variants')
	const group = owner.getByRole('button', { name: /^Not used on any page/ })
	const oldCard = owner.locator('.map-row', { hasText: 'Old card' })
	const oldTiles = owner.locator('[data-tile-id^="var:old-card"]')
	answer.unused = {
		all: (await owner.locator('.map-row', { hasText: 'All variants' }).innerText()).replace(/\D+/g, ''),
		tiles: await oldTiles.count(),
		folded: !(await oldCard.isVisible()),
	}
	await group.click()
	await owner.screenshot({ path: `${shots}/unused.png` })
	answer.unused.opened = [(await group.innerText()).trim(), (await oldCard.innerText()).split('\n')[0].trim()]
	await oldCard.click()
	await sleep(SETTLE_MS)
	answer.unused.picked = await oldTiles.count()

	// ---- The panel is collapsed, and its button on the rail opens it again
	answer.reopened = {}
	for (const [view, label, pick] of [['variants', 'Variants', 'var:spend-summary-xof4'], ['states', 'States', 'leads']]) {
		await canvas(owner, `&view=${view}&pick=${pick}`)
		const button = owner.locator('[data-slot=sidebar-rail]').getByRole('button', { name: label })
		await owner.getByRole('button', { name: 'Collapse panel' }).click()
		await button.click()
		const reopened = (await place(owner))[1]
		const shown = await owner.getByRole('button', { name: 'Collapse panel' }).isVisible()
		await button.click()
		answer.reopened[view] = { pick: reopened, shown, again: (await place(owner))[1] }
	}

	// ---- What the owner can do with an option
	await canvas(owner, SPEND)
	// The recording of this test stays the one on show, where a worker makes another after a change.
	await owner.route('**/state.json', (route) => route.abort())
	answer.menus.owner = await menu(owner, 'bars')
	await owner.screenshot({ path: `${shots}/menu.png` })
	await choose(owner, 'Make default')
	await said(owner, 'Bars')
	await sleep(SETTLE_MS)
	answer.madeDefault = { badge: await isDefault(owner), source: await source(owner) }
	// Totals was the default a moment ago, and its address and the ones of its states did not have to name it.
	const linkOf = async (tile) => {
		await owner.locator(tile).click()
		const href = await back(owner)
		await owner.keyboard.press('Escape')
		return href.split('#')[1]
	}
	const totalsEmpty = '[data-tile-id="st:spend-summary-xof4:totals:data:empty"]'
	const links = async () => {
		const option = await linkOf(tileOf('totals'))
		await rail('States')
		await owner.locator(totalsEmpty).waitFor({ timeout: 10000 })
		await sleep(SETTLE_MS)
		const state = await linkOf(totalsEmpty)
		await rail('Variants')
		await sleep(SETTLE_MS)
		return [option, state]
	}
	answer.madeDefault.links = await links()
	await undo(owner, 'Bars', 'Default restored')
	answer.defaultUndone = { badge: await isDefault(owner), source: await source(owner), links: await links() }

	// Another file has a set of the same name, earlier on the canvas: it is not the one that changes.
	const [ownRoomy, otherRoomy] = ['ijc3', 'b2c3'].map((mark) => `[data-tile-id="var:layout-${mark}:roomy"]`)
	const thread = await call(owner, 'comment_add', { anchor: JSON.stringify({ ...answer.thread.anchor, target: undefined, route: '/two', tile: { ...answer.thread.anchor.tile, group: 'Layout', groupKey: 'layout', option: 'roomy', optionLabel: 'Roomy' } }), text: 'Only on the one of Two' })
	await rail('Comments')
	await owner.getByText('Only on the one of Two').waitFor({ timeout: 10000 })
	await rail('Variants')
	await rail('Variants')
	await owner.locator(otherRoomy).waitFor({ timeout: 10000 })
	await sleep(SETTLE_MS)
	answer.sameName = {}
	for (const [key, tile] of [['own', ownRoomy], ['other', otherRoomy]]) {
		await menu(owner, '', tile)
		await choose(owner, 'Delete variant')
		answer.sameName[key] = (await question(owner)).words.includes('1 comment on Roomy')
		await owner.keyboard.press('Escape')
		await owner.getByRole('dialog').waitFor({ state: 'detached', timeout: 10000 })
	}
	await menu(owner, '', ownRoomy)
	await choose(owner, 'Make default')
	await said(owner, 'Roomy')
	await sleep(SETTLE_MS)
	answer.sameName.defaults = await owner.locator('[data-tile-id^="var:layout-"]:has-text("Default")').evaluateAll((all) => all.map((t) => t.getAttribute('data-tile-id')).sort())
	await undo(owner, 'Roomy', 'Default restored')
	// Once its option has gone the comment is closed: it does not move to the option of the same name.
	const listedOpen = async () => {
		await rail('Comments')
		await sleep(SETTLE_MS)
		const n = await owner.getByText('Only on the one of Two').count()
		await rail('Variants')
		await sleep(SETTLE_MS)
		return n
	}
	answer.sameName.open = [await listedOpen()]
	await menu(owner, '', ownRoomy)
	await choose(owner, 'Delete variant')
	await owner.getByRole('dialog').getByRole('button', { name: 'Delete' }).click()
	await said(owner, 'Deleted Roomy')
	await sleep(SETTLE_MS)
	answer.sameName.open.push(await listedOpen())
	await undo(owner, 'Deleted Roomy', 'Restored Roomy')
	answer.sameName.open.push(await listedOpen())
	await call(owner, 'comment_delete', { comment: thread.id })
	await owner.unroute('**/state.json')

	await canvas(owner, SPEND)
	await menu(owner, 'bars')
	await choose(owner, 'Delete variant')
	answer.delete = await question(owner)
	await owner.screenshot({ path: `${shots}/delete.png` })
	await owner.keyboard.press('Escape')
	await owner.getByRole('dialog').waitFor({ state: 'detached', timeout: 10000 })
	answer.delete.escapeCancels = (await tiles(owner)).length === 4
	// The key asks the same: with a tooltip on show, and from the enlarged option, which goes back to its tile first.
	await owner.locator(tileOf('bars')).click()
	await owner.getByRole('button', { name: 'Zoom in' }).hover()
	await owner.locator('[role="tooltip"]').first().waitFor({ state: 'attached', timeout: 10000 })
	await owner.keyboard.press('Delete')
	answer.deleteKey = [(await question(owner)).title]
	await owner.keyboard.press('Escape')
	await owner.getByRole('dialog').waitFor({ state: 'detached', timeout: 10000 })
	await owner.locator(tileOf('bars')).dblclick()
	await owner.getByRole('dialog', { name: /^Preview of/ }).waitFor({ timeout: 10000 })
	// In a field over it both keys are about the words. There is none of its own today, so it gets one.
	await owner.getByRole('dialog', { name: /^Preview of/ }).evaluate((e) => e.append(Object.assign(document.createElement('input'), { id: 'typed', value: 'abc' })))
	await owner.locator('#typed').press('End')
	await owner.locator('#typed').press('Backspace')
	await owner.locator('#typed').press('Home')
	await owner.locator('#typed').press('Delete')
	await sleep(500)
	answer.typed = [await owner.locator('#typed').inputValue(), await owner.getByRole('dialog').count()]
	await owner.locator('#typed').evaluate((e) => e.remove())
	await owner.keyboard.press('Backspace')
	await owner.getByRole('dialog', { name: /^Preview of/ }).waitFor({ state: 'detached', timeout: 10000 })
	answer.deleteKey.push((await question(owner)).title)
	await owner.getByRole('dialog').getByRole('button', { name: 'Delete' }).click()
	await said(owner, 'Deleted Bars')
	await sleep(SETTLE_MS)
	answer.deleted = { tiles: await tiles(owner), source: await source(owner) }
	await undo(owner, 'Deleted Bars', 'Restored Bars')
	answer.deleteUndone = { tiles: await tiles(owner), source: await source(owner) }

	await canvas(owner, SPEND)
	await menu(owner, 'totals')
	await choose(owner, 'Keep only this')
	answer.keep = await question(owner)
	await owner.getByRole('dialog').getByRole('button', { name: 'Keep only this' }).click()
	await said(owner, 'Kept Totals')
	await sleep(SETTLE_MS)
	answer.kept = { tiles: await tiles(owner), source: await source(owner) }
	await undo(owner, 'Kept Totals', 'Options restored')
	answer.keepUndone = { tiles: await tiles(owner), source: await source(owner) }

	// ---- A prototype may have a `canvas` of its own in its addresses
	await go(owner, '#/two?canvas=blue')
	await onPrototype(owner)
	answer.ownCanvas = owner.url()

	// ---- Everybody else
	for (const who of ['editor', 'reader', 'guest']) {
		const page = await visit(who)
		await canvas(page, SPEND)
		answer.tools[who] = await page.getByRole('toolbar', { name: 'Tools' }).getByRole('button').evaluateAll((all) => all.map((b) => b.getAttribute('aria-label').split(',')[0]))
		answer.menus[who] = await menu(page, 'bars')
		await page.screenshot({ path: `${shots}/${who}.png` })
		await page.context().close()
	}
} catch (e) {
	answer.fatal = `${e.message}\n${e.stack}`.slice(0, 2000)
	for (const [i, page] of browser.contexts().flatMap((c) => c.pages()).entries()) await page.screenshot({ path: `${shots}/fatal-${i}.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
