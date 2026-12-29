// Settings -> Organisation and a join link's page, in a real browser. `test_organisation_settings.py` makes the people,
// plants the codes, reads the JSON this prints on stdout and makes the assertions.
//
//   node organisation_settings.mjs <playwright entry> <setup, as JSON>
//
// Everything is asked of the real server but two things: sending a code (no test reads an inbox), and one answer to
// `send` where some emails went out (the test site has no outgoing account, which is the other case, and real).
import { pathToFileURL } from 'node:url'

const [, , playwrightEntry, setupJson] = process.argv
const setup = JSON.parse(setupJson)
const { chromium } = await import(pathToFileURL(playwrightEntry).href)

const { host, port, sids, code, shots } = setup
const ORIGIN = `http://${host}:${port}`
const DESK = { width: 1280, height: 800 }
const PHONE = { width: 375, height: 740 }
const WAIT = 60000
const answer = { errors: [], fits: {} }
let current = null
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${host} 127.0.0.1`] })

async function open(sid, viewport = DESK, colorScheme = 'light') {
	const context = await browser.newContext({ viewport, colorScheme, deviceScaleFactor: 2 })
	context.setDefaultTimeout(WAIT)
	if (sid) await context.addCookies([{ name: 'sid', value: sid, url: ORIGIN }])
	// Not in a page's own frame, which has no storage.
	await context.addInitScript((scheme) => window === top && localStorage.setItem('theme', scheme), colorScheme)
	const page = await context.newPage()
	current = page
	page.on('pageerror', (e) => answer.errors.push(String(e).slice(0, 300)))
	// No email goes out: the test planted the codes.
	await page.route('**/*.send_code', (route) =>
		route.fulfill({ json: { data: { resend_in: 30 }, message: { resend_in: 30 } } }),
	)
	return { context, page, dialog: page.getByRole('dialog').first() }
}

async function shot(page, name) {
	// Transitions, and the toast from the step before.
	await sleep(500)
	if (shots) await page.screenshot({ path: `${shots}/${name}.png` })
}

/** Whether the panel is as wide as its dialog, or as a phone's sheet, with every control inside it. */
const fits = (page) =>
	page.evaluate(() => {
		const dialog = document.querySelector('[role="dialog"]')
		const room = dialog.getBoundingClientRect()
		const panel = dialog.querySelector('[role="tabpanel"]') ?? dialog.lastElementChild
		const out = [...panel.querySelectorAll('button, input, li')]
			.map((one) => one.getBoundingClientRect())
			.filter((box) => box.width && (box.left < room.left || box.right > room.right + 0.5))
		// Anything between the dialog and the screen that a finger could push sideways.
		let slides = false
		for (let one = panel; one; one = one.parentElement) {
			slides ||= one.scrollWidth > one.clientWidth + 1 && getComputedStyle(one).overflowX !== 'visible'
		}
		return { slides, out: out.length, inside: room.left >= 0 && room.right <= innerWidth, page: document.documentElement.scrollWidth <= innerWidth }
	})

async function panel(page) {
	await page.goto(`${ORIGIN}/settings?tab=organisation`, { waitUntil: 'load' })
	await page.getByRole('dialog').first().waitFor()
}
const ready = (dialog) => dialog.getByRole('heading', { name: /^Members/ }).waitFor()
const text = async (locator) => (await locator.innerText()).replace(/\s+/g, ' ').trim()
const rows = (dialog, list) =>
	dialog.getByRole('list', { name: list }).getByRole('listitem').evaluateAll((all) => all.map((one) => one.innerText.split('\n').map((s) => s.trim()).filter(Boolean)))
const menu = async (page, dialog, name) => {
	await dialog.getByRole('button', { name: `Actions for ${name}` }).click()
	const items = page.getByRole('menuitem')
	await items.first().waitFor()
	return (await items.allInnerTexts()).map((one) => one.replace(/\s+/g, ' ').trim())
}
const toast = async (page, words) => {
	await page.getByText(words, { exact: true }).first().waitFor()
	return true
}
/** The top dialog, over Settings. */
const top = (page) => page.getByRole('dialog').last()

async function confirmWorkEmail(scope, email) {
	await scope.getByLabel('Work email').fill(email)
	await scope.getByRole('button', { name: 'Send code' }).click()
	await scope.getByLabel('6-digit code').fill(code)
}

/** Open the Select of somebody in two organisations, and read what it offers. */
async function openOrganisations(page) {
	await page.getByRole('combobox', { name: 'Organisation' }).click()
	await page.getByRole('option').first().waitFor()
	return (await page.getByRole('option').allInnerTexts()).map((one) => one.replace(/\s+/g, ' ').trim())
}

/** Every state drawn once more at a size and theme, for looking at. */
async function draw(suffix, viewport, scheme) {
	const at = (sid) => open(sid, viewport, scheme)
	const look = async (sid, name, act = async () => {}) => {
		const { context, page, dialog } = await at(sid)
		await panel(page)
		await ready(dialog)
		await act(page, dialog)
		await shot(page, `${name}-${suffix}`)
		answer.fits[`${name}-${suffix}`] = await fits(page)
		await context.close()
	}
	const bottom = (_page, dialog) => dialog.getByRole('list').last().getByRole('listitem').last().scrollIntoViewIfNeeded()

	await look(sids.admin, '05-admin')
	await look(sids.admin, '06-admin-invited-and-removed', bottom)
	await look(sids.member, '11-member')
	await look(sids.unmanaged, '04-nobody-manages-it')
	await look(sids.longest, '13-long-text')
	await look(sids.many, '14-many-members')
	await look(sids.many, '15-many-show-more', async (_page, dialog) =>
		dialog.getByRole('button', { name: 'Show more' }).first().scrollIntoViewIfNeeded(),
	)
	await look(sids.many, '16-no-results', async (_page, dialog) => {
		await dialog.getByLabel('Search members').fill('nobody at all')
		await dialog.getByText('No members match').waitFor()
	})
	await look(sids.both, '25-two-organisations')
	await look(sids.both, '26-two-organisations-open', (page) => openOrganisations(page))
	await look(sids.admin, '07-admin-menu', (page, dialog) => menu(page, dialog, setup.names.invitee))
	await look(sids.admin, '08-remove-dialog', async (page, dialog) => {
		await menu(page, dialog, setup.names.invitee)
		await page.getByRole('menuitem', { name: `Remove ${setup.names.invitee}`, exact: true }).click()
		await page.getByRole('checkbox').waitFor()
	})
	await look(sids.admin, '09-invite-dialog', async (page, dialog) => {
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		await page.getByLabel('Work emails').fill(`tara@${setup.domain}, omar@${setup.domain}\nli@${setup.domain}`)
	})
	await look(sids.admin, '09-invite-another-domain', async (page, dialog) => {
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		await page.getByLabel('Work emails').fill('tara@gmail.com')
		await page.getByRole('button', { name: 'Send invite' }).click()
	})
	await look(sids.admin, '10-invite-email-failed', async (page, dialog) => {
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		await page.getByLabel('Work emails').fill(`tara@${setup.domain}`)
		await page.getByRole('button', { name: 'Send invite' }).click()
		await page.getByText("Couldn't send the email.").waitFor()
	})

	for (const [name, act] of [
		['01-first-use', async () => {}],
		['17-loading', (page) => page.route(/people\.overview/, () => {})],
		['18-error', (page) => page.route(/people\.overview/, (route) => route.abort())],
	]) {
		const { context, page, dialog } = await at(name === '01-first-use' ? sids.none : sids.admin)
		await act(page)
		await panel(page)
		await (name === '01-first-use'
			? dialog.getByLabel('Work email')
			: name === '17-loading'
				? dialog.getByRole('status', { name: 'Loading' })
				: dialog.getByRole('button', { name: 'Try again' })
		).waitFor()
		await shot(page, `${name}-${suffix}`)
		answer.fits[`${name}-${suffix}`] = await fits(page)
		await context.close()
	}

	for (const [name, sid, path, wait] of [
		['20-join-signed-out', '', `/join/${setup.domain}`, (page) => page.locator('#email')],
		['21-join-work-email', sids.none, `/join/${setup.domain}`, (page) => page.getByLabel('Work email')],
		['22-join-removed', sids.gone, `/join/${setup.domain}`, (page) => page.getByRole('button', { name: 'Go to my prototypes' })],
		['24-join-long-domain', sids.none, `/join/${setup.longDomain}`, (page) => page.getByLabel('Work email')],
	]) {
		const { context, page } = await at(sid)
		await page.goto(`${ORIGIN}${path}`)
		await wait(page).waitFor()
		await shot(page, `${name}-${suffix}`)
		answer.fits[`${name}-${suffix}`] = { slides: false, out: 0, inside: true, page: await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth) }
		await context.close()
	}
}

try {
	await draw('desktop', DESK, 'light')
	await draw('phone', PHONE, 'light')
	await draw('desktop-dark', DESK, 'dark')
	await draw('phone-dark', PHONE, 'dark')

	// The first person of a company, on the account they already use.
	{
		const { context, page, dialog } = await open(sids.first)
		await panel(page)
		await confirmWorkEmail(dialog, setup.firstEmail)
		await ready(dialog)
		answer.first = { panel: await text(dialog.getByRole('tabpanel')), tab: await text(dialog.getByRole('tab', { name: /Organisation/ })) }
		await shot(page, '02-first-one-here-desktop')
		await dialog.getByRole('button', { name: 'Become admin' }).click()
		await dialog.getByRole('button', { name: 'Invite', exact: true }).waitFor()
		answer.first.admin = await rows(dialog, 'Members')
		answer.first.menu = await menu(page, dialog, setup.names.first)
		await shot(page, '03-first-admin-desktop')
		await context.close()
	}
	{
		const { context, page, dialog } = await open(sids.first, PHONE)
		await panel(page)
		await ready(dialog)
		await shot(page, '03-first-admin-phone')
		await context.close()
	}

	// A member: the list and the link, no menus.
	{
		const { context, page, dialog } = await open(sids.member)
		await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: ORIGIN }).catch(() => {})
		await page.addInitScript(() => {
			window.__copied = ''
			const keep = async (value) => void (window.__copied = value)
			Object.defineProperty(navigator, 'clipboard', { value: { writeText: keep }, configurable: true })
		})
		await panel(page)
		await ready(dialog)
		await dialog.getByRole('button', { name: 'Copy join link' }).click()
		await dialog.getByText('Copied', { exact: true }).waitFor()
		answer.member = {
			rows: await rows(dialog, 'Members'),
			buttons: await dialog.getByRole('tabpanel').getByRole('button').evaluateAll((all) => all.map((one) => one.getAttribute('aria-label') || one.innerText)),
			lists: await dialog.getByRole('tabpanel').getByRole('list').count(),
			copied: await page.evaluate(() => window.__copied),
		}
		await context.close()
	}

	// An admin's whole day.
	{
		const { context, page, dialog } = await open(sids.admin)
		await panel(page)
		await ready(dialog)
		const { invitee, other } = setup.names
		answer.admin = { menu: await menu(page, dialog, other) }
		await page.getByRole('menuitem', { name: 'Make admin' }).click()
		await toast(page, `${other} is now an admin`)
		await sleep(800)
		answer.admin.made = await rows(dialog, 'Members')
		answer.admin.menuOfAdmin = await menu(page, dialog, other)
		await page.getByRole('menuitem', { name: 'Remove admin' }).click()
		await toast(page, `${other} is no longer an admin`)
		await sleep(800)

		await menu(page, dialog, invitee)
		await page.getByRole('menuitem', { name: `Remove ${setup.names.invitee}`, exact: true }).click()
		await page.getByRole('checkbox').waitFor()
		answer.admin.removeDialog = await text(top(page))
		answer.admin.ticked = await page.getByRole('checkbox').isChecked()
		await top(page).getByRole('button', { name: 'Remove', exact: true }).click()
		await toast(page, `Removed ${invitee}`)
		await sleep(800)
		answer.admin.afterRemoval = { members: await rows(dialog, 'Members'), removed: await rows(dialog, 'Removed') }

		await dialog.getByRole('button', { name: `Add ${invitee} back` }).click()
		await sleep(1500)
		answer.admin.afterAddBack = { members: await rows(dialog, 'Members'), removed: await rows(dialog, 'Removed') }

		answer.admin.invited = await rows(dialog, 'Invited')
		await menu(page, dialog, setup.waiting)
		await page.getByRole('menuitem', { name: 'Cancel invite' }).click()
		await toast(page, 'Invite cancelled')
		await sleep(800)
		answer.admin.afterCancel = await rows(dialog, 'Invited')

		// The field refuses another domain before anything is sent.
		let sends = 0
		page.on('request', (request) => (sends += request.url().includes('organisation_invites.send') ? 1 : 0))
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		const field = page.getByLabel('Work emails')
		await field.fill(`tara@${setup.domain}, tara@gmail.com`)
		await page.getByRole('button', { name: 'Send 2 invites' }).click()
		answer.admin.anotherDomain = { said: await text(top(page)), sends }

		// The test site has no outgoing email, so this is the real refusal.
		await field.fill(`tara@${setup.domain}`)
		await page.getByRole('button', { name: 'Send invite' }).click()
		await page.getByText("Couldn't send the email.").waitFor()
		answer.admin.mailFailed = { said: await text(top(page)), copy: await top(page).getByRole('button', { name: 'Copy join link' }).count() }
		await page.getByRole('button', { name: 'Done' }).click()

		await page.route(/invites\.send/, (route) =>
			route.fulfill({
				json: {
					message: {
						results: ['sent', 'sent', 'member', 'invited', 'removed', 'limit'].map((outcome) => ({ email: `${outcome}@${setup.domain}`, outcome })),
						invited: { rows: [{ email: `sent@${setup.domain}`, sent: 'just now' }], total: 1 },
					},
				},
			}),
		)
		await dialog.getByRole('button', { name: 'Invite', exact: true }).click()
		await field.fill(`a@${setup.domain} b@${setup.domain}`)
		await page.getByRole('button', { name: 'Send 2 invites' }).click()
		await page.getByText('Invited 2 people.').waitFor()
		answer.admin.focused = await page.evaluate(() => document.activeElement.textContent.trim())
		answer.admin.mixed = await text(top(page))
		await shot(page, '10-invite-some-skipped-desktop')
		await context.close()
	}

	// 200 and more: a batch, the next one, and a search that asks the server.
	{
		const { context, page, dialog } = await open(sids.many)
		await panel(page)
		await ready(dialog)
		const count = () => dialog.getByRole('list', { name: 'Members' }).getByRole('listitem').count()
		answer.many = { first: await count(), said: await text(dialog.getByRole('status').filter({ hasText: ' of ' })) }
		await dialog.getByRole('button', { name: 'Show more' }).click()
		await sleep(1500)
		answer.many.second = await count()
		// Everything on screen comes back after a change to a row far down.
		await menu(page, dialog, setup.farDown)
		await page.getByRole('menuitem', { name: 'Make admin' }).click()
		await toast(page, `${setup.farDown} is now an admin`)
		await sleep(1500)
		answer.many.afterChange = await count()
		answer.many.made = (await rows(dialog, 'Members')).slice(0, 2)
		await dialog.getByLabel('Search members').fill(setup.lastOfMany)
		await sleep(1500)
		answer.many.found = await rows(dialog, 'Members')
		await dialog.getByLabel('Search members').fill('nobody at all')
		await dialog.getByText('No members match').waitFor()
		answer.many.none = await text(dialog.getByRole('heading', { name: /^Members/ }))
		await dialog.getByRole('button', { name: 'Clear search' }).click()
		await sleep(1500)
		answer.many.cleared = await count()
		await context.close()
	}

	// Somebody in two: it opens on the one they manage, and each has its own people and its own admins.
	{
		const { context, page, dialog } = await open(sids.both)
		await panel(page)
		await ready(dialog)
		const seen = async () => ({
			picked: await text(page.getByRole('combobox', { name: 'Organisation' })),
			panel: await text(dialog.getByRole('tabpanel')),
			rows: await rows(dialog, 'Members'),
			tab: await text(dialog.getByRole('tab', { name: /Organisation/ })),
			invite: await dialog.getByRole('button', { name: 'Invite', exact: true }).count(),
			menus: await dialog.getByRole('button', { name: /^Actions for/ }).count(),
		})
		answer.both = { first: await seen(), options: await openOrganisations(page) }
		await page.getByRole('option').filter({ hasText: setup.both.otherDomain }).click()
		await dialog.getByText(setup.both.otherPerson).first().waitFor()
		answer.both.second = await seen()
		// And a change after going back is made in the one on screen.
		await openOrganisations(page)
		await page.getByRole('option').filter({ hasText: setup.both.domain }).click()
		await dialog.getByText(setup.both.person).first().waitFor()
		await menu(page, dialog, setup.both.person)
		await page.getByRole('menuitem', { name: 'Make admin' }).click()
		await toast(page, `${setup.both.person} is now an admin`)
		await sleep(800)
		answer.both.back = await seen()
		await context.close()
	}

	// Ten people: a search outlives the tenth one going, and a change outlives a search.
	{
		const { context, page, dialog } = await open(sids.ten)
		await panel(page)
		await ready(dialog)
		const search = dialog.getByLabel('Search members')
		const remove = async (name) => {
			await menu(page, dialog, name)
			await page.getByRole('menuitem', { name: `Remove ${name}`, exact: true }).click()
			const button = top(page).getByRole('button', { name: 'Remove', exact: true })
			await button.and(page.locator(':enabled')).waitFor()
			await button.click()
			await toast(page, `Removed ${name}`)
		}
		await search.fill('Crew')
		await sleep(1200)
		await remove('Crew C')
		await sleep(1200)
		answer.ten = { heading: await text(dialog.getByRole('heading', { name: /^Members/ })), field: await search.count(), typed: await search.inputValue() }

		// The next answer for the whole panel is slow, and they type before it lands.
		await page.route(/people\.overview/, async (route) => {
			await sleep(2000)
			await route.continue()
		})
		await remove('Crew D')
		await search.fill('Crew E')
		await sleep(4000)
		await page.unroute(/people\.overview/)
		answer.ten.typedMeanwhile = { members: await rows(dialog, 'Members'), removed: await rows(dialog, 'Removed') }

		await search.fill('')
		await sleep(1200)
		answer.ten.cleared = { field: await search.count(), rows: (await rows(dialog, 'Members')).length }
		await dialog.getByRole('button', { name: 'Add Crew C back' }).click()
		answer.ten.added = await toast(page, 'Added Crew C back')
		await sleep(800)
		await dialog.getByRole('button', { name: `Add ${setup.ten.accountGone} back` }).click()
		answer.ten.mayJoin = await toast(page, `${setup.ten.accountGone} can join again`)
		await context.close()
	}

	// Removing somebody who reads a shared inbox takes that inbox's accounts out too, and the dialog names them.
	{
		const { context, page, dialog } = await open(sids.inboxes)
		await panel(page)
		await ready(dialog)
		answer.inboxes = {}
		for (const [key, name] of [
			['one', 'Ben Ocampo'],
			['two', 'Cy Duarte'],
			['none', 'Support'],
		]) {
			await menu(page, dialog, name)
			await page.getByRole('menuitem', { name: `Remove ${name}`, exact: true }).click()
			await top(page).getByRole('button', { name: 'Remove', exact: true }).and(page.locator(':enabled')).waitFor()
			answer.inboxes[key] = await text(top(page))
			await shot(page, `29-remove-shared-inbox-${key}-desktop`)
			await top(page).getByRole('button', { name: 'Cancel' }).click()
			await sleep(500)
		}
		await context.close()
	}

	// From one organisation's prototypes to another's in one tab: never the old cards under the new name.
	{
		const { context, page } = await open(sids.mover)
		await page.goto(`${ORIGIN}/organisation`)
		await page.getByText(setup.mover.oldCard).first().waitFor()
		await page.evaluate((path) => document.querySelector('#app').__vue_app__.config.globalProperties.$router.push(path), `/join/${setup.both.otherDomain}`)
		await page.getByLabel('Work email').waitFor()
		await page.route(/organisation_prototypes/, async (route) => {
			await sleep(3000)
			await route.continue()
		})
		await confirmWorkEmail(page, setup.mover.email)
		await page.waitForURL((url) => url.pathname === '/organisation')
		await sleep(1000)
		const card = (title) => page.getByText(title).count()
		answer.mover = { meanwhile: await card(setup.mover.oldCard) }
		await page.getByText(setup.mover.newCard).first().waitFor()
		answer.mover.after = await card(setup.mover.oldCard)
		await context.close()
	}

	// The panel failed, and Try again works.
	{
		const { context, page, dialog } = await open(sids.member)
		await page.route(/people\.overview/, (route) => route.abort())
		await panel(page)
		await dialog.getByRole('button', { name: 'Try again' }).waitFor()
		await page.unroute(/people\.overview/)
		await dialog.getByRole('button', { name: 'Try again' }).click()
		await ready(dialog)
		answer.triedAgain = true
		await context.close()
	}

	// ---------------------------------------------------------------- the join link

	const where = (page) => page.evaluate(() => location.pathname + location.search)
	const join = `/join/${setup.domain}`
	answer.join = {}

	// Signed out, and new: sign in with a code, pick a username, land where the colleagues' work is.
	{
		const { context, page } = await open('')
		await page.goto(`${ORIGIN}${join}`)
		await page.locator('#email').waitFor()
		answer.join.login = { path: await where(page), text: await text(page.locator('main')) }
		await page.fill('#email', setup.newEmail)
		await page.keyboard.press('Enter')
		await page.locator('#step-code').waitFor()
		await page.keyboard.type(code)
		await page.waitForURL('**/welcome')
		await page.getByText('is available').waitFor()
		await page.getByLabel('Name', { exact: true }).fill('Nadia Newcomer')
		await page.getByRole('button', { name: 'Continue' }).click()
		await page.waitForURL((url) => url.pathname === '/organisation')
		answer.join.newcomer = await where(page)
		await context.close()
	}

	// Signed in with another address: the work email step, there.
	{
		const { context, page } = await open(sids.joiner)
		await page.goto(`${ORIGIN}${join}`)
		await page.getByLabel('Work email').waitFor()
		answer.join.outside = { text: await text(page.locator('body')), bar: await page.locator('header').count() }
		await page.getByLabel('Work email').fill('me@elsewhere.example')
		await page.getByRole('button', { name: 'Send code' }).click()
		await page.getByText(`Use your @${setup.domain} email.`).waitFor()

		await confirmWorkEmail(page, setup.takenEmail)
		await page.getByRole('button', { name: 'Sign in with it' }).waitFor()
		answer.join.ownAccount = await text(page.locator('body'))
		await shot(page, '23-join-own-account-desktop')
		await page.getByRole('button', { name: 'Use another email' }).click()

		await confirmWorkEmail(page, setup.goneEmail)
		await page.getByRole('button', { name: 'Go to my prototypes' }).waitFor()
		answer.join.goneAfterCode = await text(page.locator('body'))
		await context.close()
	}
	{
		const { context, page } = await open(sids.second)
		await page.goto(`${ORIGIN}${join}`)
		await confirmWorkEmail(page, setup.secondEmail)
		await page.waitForURL((url) => url.pathname === '/organisation')
		answer.join.joined = await where(page)
		await context.close()
	}
	// "Sign in with it" ends this session and the link is still where signing in leads.
	{
		const { context, page } = await open(sids.switcher)
		await page.goto(`${ORIGIN}${join}`)
		await confirmWorkEmail(page, setup.takenEmail)
		await page.getByRole('button', { name: 'Sign in with it' }).click()
		await page.locator('#email').waitFor()
		answer.join.switched = { path: await where(page), text: await text(page.locator('main')) }
		await page.fill('#email', setup.takenEmail)
		await page.keyboard.press('Enter')
		await page.locator('#step-code').waitFor()
		await page.keyboard.type(code)
		await page.waitForURL((url) => url.pathname === '/organisation')
		answer.join.switchedTo = await where(page)
		await context.close()
	}
	for (const [name, sid, path] of [
		['member', sids.member, join],
		['nothingShared', sids.unmanaged, `/join/${setup.quietDomain}`],
	]) {
		const { context, page } = await open(sid)
		await page.goto(`${ORIGIN}${path}`)
		await page.waitForURL((url) => !url.pathname.startsWith('/join'))
		answer.join[name] = await where(page)
		await context.close()
	}
	{
		const { context, page } = await open(sids.gone)
		await page.goto(`${ORIGIN}${join}`)
		await page.getByRole('button', { name: 'Go to my prototypes' }).waitFor()
		answer.join.removed = await text(page.locator('body'))
		await page.getByRole('button', { name: 'Go to my prototypes' }).click()
		await page.waitForURL((url) => url.pathname === '/')
		await context.close()
	}
	// GitHub names a work address for her, which proves nothing. Every place that asks for one has it filled in.
	{
		const { context, page, dialog } = await open(sids.named)
		const filled = async (scope) => {
			const field = scope.getByLabel('Work email')
			await field.waitFor()
			await sleep(1200)
			return field.inputValue()
		}
		const { domain, username, page: ownPage } = setup.named
		answer.named = {}
		await page.goto(`${ORIGIN}/u/${username}/never-there`)
		await page.getByRole('button', { name: 'Add your work email' }).click()
		answer.named.closed = await filled(page)
		await page.goto(`${ORIGIN}/join/${domain}`)
		answer.named.join = await filled(page)
		await page.goto(`${ORIGIN}${join}`)
		answer.named.joinAnother = await filled(page)
		await page.goto(`${ORIGIN}/settings?tab=profile`)
		await dialog.getByRole('button', { name: 'Add', exact: true }).click()
		answer.named.profile = await filled(dialog)
		await page.goto(`${ORIGIN}/u/${username}/${ownPage}`)
		await page.locator('[data-sketch-ui="share"] button').click()
		await dialog.getByRole('combobox', { name: /Who can open it/ }).click()
		await page.getByRole('option', { name: /organisation/ }).click()
		answer.named.share = await filled(dialog)
		await shot(page, '27-share-work-email-filled-desktop')

		await panel(page)
		answer.named.panel = await filled(dialog)
		await shot(page, '28-work-email-filled-desktop')
		await dialog.getByRole('button', { name: 'Send code' }).click()
		await dialog.getByLabel('6-digit code').fill(code)
		await ready(dialog)
		answer.named.member = true
		await context.close()
	}
	// Two of them: nobody can say which, until a join link does.
	{
		const { context, page, dialog } = await open(sids.twice)
		await panel(page)
		await dialog.getByLabel('Work email').waitFor()
		await sleep(1200)
		answer.twice = { panel: await dialog.getByLabel('Work email').inputValue() }
		await page.goto(`${ORIGIN}${join}`)
		await page.getByLabel('Work email').waitFor()
		answer.twice.join = await page.getByLabel('Work email').inputValue()
		await context.close()
	}
	// Signing out from the top bar still leads to the feed.
	{
		const { context, page } = await open(sids.leaver)
		await page.goto(`${ORIGIN}/`)
		await page.getByRole('button', { name: setup.names.leaver }).or(page.locator('header button').last()).last().click()
		await page.getByRole('menuitem', { name: 'Log out' }).click()
		await page.waitForURL('**/feed')
		answer.loggedOut = await where(page)
		await context.close()
	}
} catch (e) {
	answer.fatal = String(e.stack ?? e).slice(0, 3000)
	answer.failedAt = current ? current.url() : ''
	await current?.screenshot({ path: `${shots || '.'}/failed.png` }).catch(() => {})
} finally {
	await browser.close()
}

process.stdout.write(JSON.stringify(answer))
