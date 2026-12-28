// The sitemap: every screen the router has, a real address for each, and how they lead to each other. The router says
// which screens there are; the pages, as they draw, say where their links go; and the source says where a button goes
// that is no link (`router.push('/orders/' + id)`). A screen that takes an id is reached the way a person reaches it: by
// a link, an address the source writes, or by pressing a row.
import { act, CONTROL, find, isOff, layer, popups, press, visible, words } from './act'
import { readsTheme, still } from './capture'
import { frames, open, settled, sleep, type Env, type World } from './worlds'
import type { Screen, Snap } from './types'

type Rec = { path: string; name?: any; meta: any; components?: any; redirect?: any; children: any[]; aliasOf?: any }
type Page = {
  rec: Rec
  id: string
  path: string
  file: string
  label: string
  area: string
  heading: string
  // Links the page drew: the screen's id and whether it sits in the app's own navigation.
  links: { to: string; nav: boolean }[]
  problem: string
}
export type Site = {
  screens: Screen[]
  areas: { name: string; ids: string[] }[]
  links: [string, string][]
  home: string
  // The screen a route is on, '' for none.
  at: (route: any) => string
  problems: string[]
  // The file each screen is written in, by its id.
  files: Record<string, string>
  // Addresses that all send people to one screen: something there has to be done first (gate.ts).
  hidden: { path: string; id: string }[]
  theme: '' | 'light' | 'dark'
}

export const humanise = (s: string) => {
  const t = s.replace(/([a-z\d])([A-Z])/g, '$1 $2').replace(/[-_/]+/g, ' ').trim().toLowerCase()
  return (t.charAt(0).toUpperCase() + t.slice(1)).replace(/\b(kpi|id|api|ui|faq|sla|crm|url|hr|ai|pos)\b/gi, (m) => m.toUpperCase())
}
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
const singular = (s: string) => (/ies$/.test(s) ? s.replace(/ies$/, 'y') : /(ss|us|is|news|s?tatus)$/i.test(s) ? s : /(ch|sh|x|ss)es$/.test(s) ? s.replace(/es$/, '') : s.replace(/s$/, ''))
const wild = (p: string) => /\(\.\*\)|\*/.test(p)
const isRoute = (s: string) => /^\/(?!\/)/.test(s) && !s.includes('/:')

// ---- The source --------------------------------------------------------------------------
const TEXT = /(['"`])(\/(?:[^'"`\s\\$]|\$\{[^}]*\})*)\1/g
const NAMED = /\bname:\s*(['"])([\w .:-]+)\1/g
// Every address a file writes, with `*` where a value goes in, and every route it names.
function refsOf(src: string) {
  const paths = new Set<string>()
  const names = new Set<string>()
  for (const m of src.matchAll(TEXT)) {
    const p = m[2].replace(/\$\{[^}]*\}/g, '*').split(/[?#]/)[0]
    if (p === '/' ? new RegExp(`(to=|push\\(|replace\\(|to:\\s*)['"\`]/['"\`]`).test(src) : p.length > 1) paths.add(p.endsWith('/') && p !== '/' ? p + '*' : p)
  }
  for (const m of src.matchAll(NAMED)) names.add(m[2])
  return { paths, names }
}

// ---- The router --------------------------------------------------------------------------
export const recOf = (route: any): Rec | null => {
  const r = route?.matched?.[route.matched.length - 1]
  return r ? (r.aliasOf ?? r) : null
}
const compOf = (r: Rec) => r.components?.default
const fileOf = (r: Rec) => String(compOf(r)?.__file ?? '')

function records(world: World): Rec[] {
  const out: Rec[] = []
  for (const r of world.router.getRoutes() as unknown as Rec[]) {
    if (r.aliasOf || r.redirect || !compOf(r) || wild(r.path)) continue
    // A parent whose own address shows a child is that child's frame, not a screen.
    if (!r.path.includes(':') && recOf(world.router.resolve(r.path)) !== r) continue
    if (r.path.includes(':') && r.children.some((c) => c.path === '' || c.path === '/')) continue
    if (!out.some((o) => o.path === r.path)) out.push(r)
  }
  return out
}

// The screens of the router, each with an id made of its address, and which one a route is on. A new world has records of
// its own: the same path is the same screen.
export function locate(world: World) {
  const recs = records(world)
  const ids = new Map<Rec, string>()
  for (const r of recs) {
    const base = slug(r.path) || 'home'
    let id = base
    for (let n = 2; [...ids.values()].includes(id); n++) id = `${base}-${n}`
    ids.set(r, id)
  }
  const byPath = new Map(recs.map((r) => [r.path, ids.get(r)!]))
  return { recs, ids, byPath, at: (route: any) => byPath.get(recOf(route)?.path ?? '') ?? '' }
}

// ---- Names -------------------------------------------------------------------------------
const PLAIN = /(^|\s+)(page|view|screen|index)$/i
const DOES = /^(new|create|add|edit|update|import|export|review|share|print|preview|invite|customi[sz]e|settings|history|activity|reports?|analytics|overview|members)$/i
function nameOf(p: Page, all: Page[], shout: (s: string) => string) {
  if (typeof p.rec.meta?.title === 'string' && p.rec.meta.title) return p.rec.meta.title
  if (p.label) return p.label
  const segs = p.rec.path.split('/').filter(Boolean)
  // One component on several addresses is named by the address, as its file says nothing of which it is.
  const shared = all.filter((o) => compOf(o.rec) === compOf(p.rec)).length > 1
  const file = p.file.split('/').pop()?.replace(/\.vue$/, '') ?? ''
  const plain = humanise(typeof p.rec.name === 'string' && p.rec.name ? p.rec.name : file)
  const own = plain.replace(PLAIN, '')
  if (!segs.length) return shout(own && !shared ? own : 'Home')
  const last = segs[segs.length - 1]
  const things = segs.filter((s) => !s.startsWith(':'))
  // "/orders/new" is "New order", whatever its file is called.
  if (DOES.test(last) && things.length > 1 && things[things.length - 2].length > 2 && (shared || !own || DOES.test(own))) return shout(`${humanise(last)} ${singular(humanise(things[things.length - 2])).toLowerCase()}`)
  if (!shared && own) return shout(own)
  if (!last.startsWith(':')) return shout(humanise(last))
  // "/f/:id" says nothing: the file does.
  const thing = things.length && things[things.length - 1].length > 2 ? humanise(things[things.length - 1]) : ''
  if (!thing) return shout(own || plain || 'Detail')
  return shout(last.endsWith('?') ? thing : `${singular(thing)} detail`)
}
// Words the prototype writes in capitals (RFQ, GST) are written so in every name.
function shouter(texts: string[]) {
  const up = new Set(texts.flatMap((t) => t.match(/\b[A-Z]{2,5}(?=s?\b)/g) ?? []))
  return (s: string) => s.replace(/\b[a-z]{2,6}\b/gi, (w) => (up.has(w.toUpperCase()) ? w.toUpperCase() : /s$/i.test(w) && up.has(w.slice(0, -1).toUpperCase()) ? w.slice(0, -1).toUpperCase() + 's' : w))
}

// What the page says beside the app's own frame.
const plain = (t: string) => {
  try {
    return decodeURIComponent(t)
  } catch {
    return t
  }
}
const mainText = () => {
  const app = document.querySelector<HTMLElement>('main') ?? document.getElementById('app')!
  const flat = (t: string) => t.replace(/\s+/g, ' ').trim()
  return [...app.querySelectorAll<HTMLElement>(NAV)].reduce((text, bar) => text.replace(flat(bar.innerText) || ' ', ' '), flat(app.innerText))
}

// ---- The walk ----------------------------------------------------------------------------
export const NAV = 'nav,aside,[role=navigation],[data-sidebar],[class*=sidebar i]'
const clean = (s: string) => s.replace(/,\s*\d[\d,.]*\s+\w+$/, '').replace(/\s*[\d,.]+\+?$/, '').replace(/\s+[⌘⇧⌥⌃].*$/, '').trim()
function linkWords(a: Element) {
  const leaf = [...a.querySelectorAll<HTMLElement>('*')].filter((e) => !e.children.length && /\p{L}{2}/u.test(e.innerText ?? ''))[0]
  return clean((leaf?.innerText || words(a)).replace(/\s+/g, ' ').trim())
}

// The recorder's page is light, so dark is the prototype's own doing. One that is light and turns a switch to dark back
// has no dark look; one that only starts light has, and the theme switch on its page shows it.
async function ownTheme(env: Env): Promise<Site['theme']> {
  const root = document.documentElement
  if (root.dataset.theme === 'dark') return 'dark'
  const was = env.scheme()
  env.paint('dark')
  await sleep(50)
  const held = root.dataset.theme !== 'dark'
  env.paint(was)
  return held ? 'light' : ''
}

export async function siteOf(env: Env, deadline: number, keep: (key: string, snap: Snap) => void, walk = true): Promise<Site> {
  const problems: string[] = []
  let world = await open(env, '/')
  const theme = await ownTheme(env)
  env.themed = theme ? null : readsTheme(env.files)
  const { recs, ids, byPath, at } = locate(world)

  if (!walk) {
    const home = at(world.route())
    world.end()
    return { screens: [], areas: [], links: [], home, at, problems, files: {}, hidden: [], theme }
  }

  // The first address known for a screen, best first: a link on a page beats one the source writes.
  const address = new Map<string, string>()
  const offer = (to: string) => {
    if (!isRoute(to)) return ''
    const route = world.router.resolve(to)
    const id = at(route)
    if (id && !address.has(id) && !to.includes('*')) address.set(id, route.fullPath)
    return id
  }
  const written = new Set<string>()
  const refs = new Map<string, ReturnType<typeof refsOf>>()
  for (const [f, src] of Object.entries(env.files)) if (/\.(vue|ts|js)$/.test(f) && !/^src\/(flows\/|router\.)/.test(f)) refs.set(f, refsOf(src))
  for (const r of refs.values()) for (const p of r.paths) if (!p.includes('*')) written.add(p)

  const pages = new Map<string, Page>()
  const sent: { path: string; id: string; to: string }[] = []
  const navs = new Map<string, { label: string; section: string; order: number }>()
  const votes = new Map<string, Map<string, number>>()
  let order = 0

  // What the page on show says: its links, and the words the navigation has for each screen.
  function read(p: Page) {
    const seen = new Set<string>()
    for (const a of document.querySelectorAll<HTMLAnchorElement>('a[href^="#/"]')) {
      const to = offer(a.getAttribute('href')!.slice(1))
      if (!to) continue
      const nav = !!a.closest(NAV)
      if (!seen.has(to + nav)) p.links.push({ to, nav })
      seen.add(to + nav)
      if (!nav || a.closest('[aria-label*=pagination i],[aria-label*=breadcrumb i]')) continue
      if (!navs.has(to)) navs.set(to, { label: '', section: sectionOf(a), order: order++ })
      const said = linkWords(a)
      const v = votes.get(to) ?? votes.set(to, new Map()).get(to)!
      if (said) v.set(said, (v.get(said) ?? 0) + 1)
    }
  }

  let last = ''
  async function visit(id: string, to: string): Promise<Page | null> {
    const rec = recs.find((r) => ids.get(r) === id)!
    const page: Page = { rec, id, path: to, file: '', label: '', area: '', heading: '', links: [], problem: '' }
    const before = world.error()
    try {
      await Promise.race([world.router.push(to), new Promise((_, no) => setTimeout(() => no(new Error('its address did not open')), 4000))])
      await settled(env)
    } catch (e: any) {
      page.problem = `This screen did not open: ${e?.message ?? e}`
    }
    const now = recOf(world.route())
    page.file = fileOf((now?.path === rec.path ? now : rec) as Rec)
    if (!page.problem && at(world.route()) !== id) {
      // It sends people on to another screen, so it is no screen of its own.
      if (at(world.route())) {
        sent.push({ path: to, id, to: at(world.route()) })
        return null
      }
      page.problem = 'This address shows nothing.'
    }
    // Something left open by a page before this one covers it: it is drawn again, on its own.
    if (!page.problem && id !== last && last && layer()) {
      world.end()
      world = await open(env, to)
      if (at(world.route()) !== id) page.problem = 'This address shows nothing.'
    }
    last = id
    const wrong = world.error()
    if (wrong && wrong !== before) page.problem ||= `This screen has an error: ${wrong}`
    if (!document.getElementById('app')!.firstElementChild) page.problem ||= 'This screen is empty.'
    page.path = page.problem ? to : world.path()
    page.heading = words(document.querySelector('main h1, h1') ?? document.createElement('i')).slice(0, 60)
    read(page)
    // What a page before this one had to say.
    env.quiet()
    if (document.querySelector('[data-sonner-toast]')) await frames(2)
    // It is where its address leads, whatever was visited on the way here.
    ;[world.start, world.did] = [page.path, []]
    keep(id, await still(env))
    pages.set(id, page)
    if (page.problem) {
      // An app that threw may be left half drawn.
      world.end()
      world = await open(env, '/')
    }
    return page
  }

  const started = world.path()
  const todo = recs.filter((r) => !r.path.includes(':') || /:\w+(\([^)]*\))?\?$/.test(r.path) && !r.path.replace(/\/:\w+(\([^)]*\))?\?$/, '').includes(':'))
  const root = at(world.router.resolve('/'))
  if (root && at(world.route()) && root !== at(world.route())) sent.push({ path: '/', id: root, to: at(world.route()) })
  const home = at(world.route()) || (todo[0] ? ids.get(todo[0])! : '')
  if (home) {
    address.set(home, started)
    await visit(home, started)
  }
  const gone = new Set<string>()
  const go = async (id: string, to: string) => {
    if (pages.has(id) || gone.has(id)) return
    if (performance.now() > deadline) return
    if (!(await visit(id, to))) gone.add(id)
  }
  for (const r of todo) await go(ids.get(r)!, r.path.replace(/\/:\w+(\([^)]*\))?\?$/, '') || '/')
  for (const p of written) offer(p)
  // Screens that take an id, as their addresses turn up; each one drawn may link to more.
  const waiting = () => recs.filter((r) => !pages.has(ids.get(r)!) && !gone.has(ids.get(r)!))
  for (let more = true; more && performance.now() < deadline; ) {
    more = false
    for (const r of waiting()) {
      const to = address.get(ids.get(r)!)
      if (!to) continue
      await go(ids.get(r)!, to)
      more = true
    }
  }

  // ---- Where the source of a page leads, through what it imports
  const shared = new Set<string>()
  const appFiles = reach('src/App.vue', env, new Set(recs.map((r) => pages.get(ids.get(r)!)?.file ?? '')))
  const targets = (files: Set<string>) => {
    const out = new Set<string>()
    for (const f of files) {
      const r = refs.get(f)
      if (!r) continue
      for (const p of r.paths) {
        const id = at(world.router.resolve(p.replace(/\*/g, 'x')))
        if (id) out.add(id)
      }
      for (const n of r.names) {
        const rec = recs.find((x) => x.name === n)
        if (rec) out.add(ids.get(rec)!)
      }
    }
    return out
  }
  const router = Object.keys(env.files).find((f) => /^src\/router\.(ts|js)$/.test(f)) ?? ''
  const pageFiles = new Set([...pages.values()].map((p) => p.file))
  const leads = new Map<string, Set<string>>()
  for (const p of pages.values()) leads.set(p.id, p.file ? targets(minus(reach(p.file, env, pageFiles), router)) : new Set())
  // What nearly every page leads to comes from the frame they share.
  const tally = new Map<string, number>()
  for (const s of leads.values()) for (const id of s) tally.set(id, (tally.get(id) ?? 0) + 1)
  if (pages.size > 4) for (const [id, n] of tally) if (n > pages.size * 0.6) shared.add(id)
  for (const id of targets(minus(appFiles, router))) shared.add(id)

  // ---- Screens still without an address: press what the pages that lead to them have to press
  const pressed: [string, string][] = []
  for (const r of waiting()) {
    const id = ids.get(r)!
    if (performance.now() > deadline) break
    const from = [...pages.values()].filter((p) => leads.get(p.id)?.has(id) && !p.problem)
    for (const p of from.slice(0, 3)) {
      const to = await rowTo(world, env, p, id, at, async () => {
        world.end()
        world = await open(env, p.path)
      })
      if (!to) continue
      address.set(id, to)
      pressed.push([p.id, id])
      await go(id, to)
      break
    }
  }
  const known = new Map<string, Set<string>>()
  // By its own name, and by what stands before it in the address: `/team/:id` and `/team/:person/notes` are about one thing.
  const learn = (p: Page) => {
    const [names, values] = [p.rec.path.split('/'), p.path.split(/[?#]/)[0].split('/')]
    names.forEach((name, i) => {
      if (!name.startsWith(':') || !values[i] || p.problem) return
      for (const key of [name.slice(1).replace(/\W.*$/, ''), names[i - 1]]) if (key && key !== 'id') known.set(key, (known.get(key) ?? new Set()).add(plain(values[i])))
    })
  }
  pages.forEach(learn)
  const simplest = (a: Rec, b: Rec) => a.path.split(':').length - b.path.split(':').length || a.path.length - b.path.length
  for (const r of waiting().sort(simplest)) {
    const id = ids.get(r)!
    if (performance.now() > deadline) problems.push(`${r.path} was not reached in time.`)
    // Nothing on any page opens it: an address made from an id the prototype's own data has.
    else {
      const { to, full } = await guess(r.path, env, world, id, at, reach(fileOf(r), env, new Set()), known, deadline)
      if (to) await go(id, to)
      const made = pages.get(id)
      if (made && full) learn(made)
      if (made && !made.problem && !full && mainText().length < 200) made.problem = 'No example was found that fills this screen. A user flow that opens it will show one.'
      if (!pages.has(id)) problems.push(`${r.path}: nothing in the prototype opens this screen.`)
    }
  }

  // ---- The app's navigation
  // Links in a bar on most pages, buttons in one, and what App.vue leads to. A page of one section has its own.
  const list = [...pages.values()]
  const often = (id: string) => list.filter((p) => p.links.some((l) => l.nav && l.to === id)).length
  const global = new Set([...navs.keys()].filter((id) => often(id) >= Math.max(1, Math.min(3, list.length - 1), list.length * 0.4)))
  // A bar inside one record (an event's Tickets, Orders, Settings) belongs to that record, not to the app.
  const inside = (id: string) => {
    const segs = pages.get(id)?.rec.path.split('/').filter(Boolean) ?? []
    return segs.some((x, i) => x.startsWith(':') && !/[?*]$/.test(x) && list.some((o) => o.id !== id && o.rec.path === '/' + segs.slice(0, Math.max(1, i + 1 === segs.length ? i : i + 1)).join('/')))
  }
  for (const id of [...global]) if (inside(id)) global.delete(id)
  if (home && pages.get(home)) {
    for (const [id, label, section] of await navButtons(world, env, pages.get(home)!, at, new Set(global), async () => {
      world.end()
      world = await open(env, started)
    })) {
      if (inside(id)) continue
      if (!navs.has(id)) navs.set(id, { label, section, order: order++ })
      global.add(id)
      if (!pages.has(id) && address.has(id)) await go(id, address.get(id)!)
    }
  }
  global.delete(home)

  // ---- Links
  const links: [string, string][] = []
  const link = (a: string, b: string) => {
    if (a && b && a !== b && pages.has(a) && pages.has(b) && !links.some((l) => l[0] === a && l[1] === b)) links.push([a, b])
  }
  for (const id of [...global].sort((a, b) => navs.get(a)!.order - navs.get(b)!.order)) link(home, id)
  for (const p of list)
    for (const l of p.links) {
      if (l.nav && global.has(l.to)) continue
      // A record's own bar is on each of its pages: it is the record that leads to them.
      const top = l.nav && inside(l.to) ? pages.get(l.to)!.rec.path.replace(/(\/:\w+(\([^)]*\))?).*$/, '$1') : ''
      link(top ? (byPath.get(top) ?? p.id) : p.id, l.to)
    }
  for (const [a, b] of pressed) link(a, b)
  for (const [a, set] of leads) for (const b of set) if (a === home || !shared.has(b)) link(a, b)
  for (const b of shared) if (!links.some((l) => l[1] === b)) link(home, b)

  world.end()

  // ---- Names and where each one sits
  const screens: Screen[] = []
  const all = [...pages.values()]
  const shout = shouter([...navs.values()].map((n) => n.label).concat([...votes.values()].flatMap((v) => [...v.keys()]), all.map((p) => p.heading)))
  for (const p of all) {
    // The name of a page of one record is that record's, not the screen's.
    if (/:\w+(\([^)]*\))?($|\/)/.test(p.rec.path)) continue
    const said = [...(votes.get(p.id) ?? [])].filter(([t]) => !/^[A-Z]{1,2}$/.test(t)).sort((a, b) => b[1] - a[1])
    // A link that says the word in the address is the one that names the page, over a "Back" or a "See all".
    const word = singular(p.rec.path.split('/').filter((x) => x && !x.startsWith(':')).pop() ?? '').toLowerCase()
    const named = said.find(([t]) => word && t.toLowerCase().includes(word.replace(/-/g, ' ').slice(0, 6))) ?? (global.has(p.id) || p.id === home ? said[0] : undefined)
    p.label = (named?.[0] ?? navs.get(p.id)?.label ?? '').slice(0, 40)
  }
  for (const p of all) {
    const name = nameOf(p, all, shout)
    screens.push({ id: p.id, name, route: p.rec.path, path: p.path, area: '', parent: '', linked: false, ...(p.problem ? { problem: p.problem } : {}) })
  }
  for (let n = 0; n < 3; n++) twins(screens)
  place(screens, links, home, global)
  const areas = areasOf(screens, home, navs)
  const most = sent.map((s) => s.to).sort((a, b) => sent.filter((s) => s.to === b).length - sent.filter((s) => s.to === a).length)[0]
  const hidden = sent.filter((s, i) => s.to === most && !pages.has(s.id) && sent.findIndex((o) => o.id === s.id) === i)
  const files = Object.fromEntries(all.map((p) => [p.id, p.file]))
  return { screens, areas, links, home, at, problems, files, hidden: hidden.length > 1 ? hidden : [], theme }
}

// Two screens of one name are told apart by the part of their address that differs.
function twins(screens: Screen[]) {
  const by = new Map<string, Screen[]>()
  for (const s of screens) by.set(s.name.toLowerCase(), [...(by.get(s.name.toLowerCase()) ?? []), s])
  for (const same of by.values()) {
    if (same.length < 2) continue
    for (const s of same) {
      const segs = s.route.split('/').filter((x) => x && !x.startsWith(':'))
      const others = same.filter((o) => o !== s).flatMap((o) => o.route.split('/'))
      const own = segs.filter((x) => !others.includes(x)).pop()
      if (own && s.route.includes(':')) s.name = `${singular(humanise(own))} detail`
      else if (own && slug(own) !== slug(s.name)) s.name = `${s.name}, ${humanise(own).toLowerCase()}`
      else if (s.route.includes(':') && same.some((o) => o !== s && !o.route.includes(':'))) s.name = `${s.name} detail`
    }
  }
}

// Each screen goes under one other: the page whose address it carries on, else the nearest page that leads to it.
function place(screens: Screen[], links: [string, string][], home: string, global: Set<string>) {
  const byId = new Map(screens.map((s) => [s.id, s]))
  const depth = new Map<string, number>([[home, 0]])
  for (const id of global) if (byId.has(id)) depth.set(id, 1)
  const queue = [home, ...global]
  const near = new Map<string, string>()
  for (let i = 0; i < queue.length; i++)
    for (const [a, b] of links) {
      if (a !== queue[i] || depth.has(b)) continue
      depth.set(b, (depth.get(a) ?? 0) + 1)
      near.set(b, a)
      queue.push(b)
    }
  const above = (s: Screen) => {
    const segs = s.route.split('/').filter(Boolean)
    for (let n = segs.length - 1; n > 0; n--) {
      const up = '/' + segs.slice(0, n).join('/')
      const hit = screens.find((o) => o !== s && o.route.replace(/\/:\w+(\([^)]*\))?\?$/, '') === up)
      if (hit && hit.id !== home) return hit.id
    }
    return ''
  }
  // A list reached only from one of its own records goes where that record is reached from.
  const under = (id: string, top: string) => {
    for (let at = id, n = 0; at && n < 20; at = above(byId.get(at)!), n++) if (at === top) return true
    return false
  }
  const from = (id: string) => {
    let up = near.get(id) ?? ''
    for (let n = 0; up && under(up, id) && n < 20; n++) up = near.get(up) ?? ''
    return up
  }
  for (const s of screens) {
    if (s.id === home) {
      s.linked = true
      continue
    }
    const up = global.has(s.id) ? '' : above(s)
    s.linked = depth.has(s.id) || !!(up && depth.has(up))
    s.parent = global.has(s.id) ? home : up || from(s.id)
  }
  // A ring of parents has no way down from the top: the link that closes it is dropped.
  for (const s of screens) {
    const seen = new Set([s.id])
    for (let p = s; p.parent; p = byId.get(p.parent)!) {
      if (!seen.has(p.parent)) {
        seen.add(p.parent)
        continue
      }
      p.parent = p.id === home ? '' : near.get(p.id) && !seen.has(near.get(p.id)!) ? near.get(p.id)! : ''
      break
    }
  }
}

// A section for each screen of the navigation and all that is under it.
function areasOf(screens: Screen[], home: string, navs: Map<string, { order: number }>) {
  const byId = new Map(screens.map((s) => [s.id, s]))
  const top = (s: Screen): Screen => {
    let at = s
    for (let n = 0; at.parent && at.parent !== home && n < 50; n++) at = byId.get(at.parent)!
    return at
  }
  const tops = new Map<string, string[]>()
  const start = byId.get(home)
  if (start) tops.set(home, [home])
  const sorted = [...screens].sort((a, b) => (navs.get(top(a).id)?.order ?? 1e6) - (navs.get(top(b).id)?.order ?? 1e6))
  for (const s of sorted) {
    if (s.id === home) continue
    const t = s.linked ? top(s) : null
    const key = t ? t.id : ''
    tops.set(key, [...(tops.get(key) ?? []), s.id])
  }
  const out: { name: string; ids: string[] }[] = []
  for (const [id, ids] of tops) {
    if (!id) continue
    const name = byId.get(id)!.name
    for (const x of ids) byId.get(x)!.area = name
    out.push({ name, ids })
  }
  const rest = tops.get('')
  if (rest) {
    for (const x of rest) byId.get(x)!.area = 'Not linked'
    out.push({ name: 'Not linked', ids: rest })
  }
  return out
}

const minus = (s: Set<string>, x: string) => (s.delete(x), s)
// The files a page is made of. Another page it imports is that page's, not its own.
function reach(file: string, env: Env, stop: Set<string>) {
  const seen = new Set([file])
  const q = [file]
  for (let i = 0; i < q.length; i++)
    for (const f of env.imports[q[i]] ?? []) if (!seen.has(f) && !stop.has(f)) (seen.add(f), q.push(f))
  return seen
}

// The heading over a link in the navigation: the section it is listed in.
function sectionOf(a: Element) {
  for (let e: Element | null = a.parentElement, n = 0; e && n < 6 && !e.matches('nav,aside'); e = e.parentElement, n++) {
    const h = e.querySelector('h2,h3,h4,h5,[data-section-label]')
    if (h && !h.contains(a) && h.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING) return clean(words(h)).slice(0, 40)
  }
  return ''
}

// ---- Pressing ----------------------------------------------------------------------------
// The rows, cards and buttons of the page that could open something, the likely ones first: `per` of each kind.
// `nav`: those of the bars too, last.
export function pressable(scope: ParentNode, limit: number, per = 2, nav = false): HTMLElement[] {
  const all = [...scope.querySelectorAll<HTMLElement>(`${CONTROL},tr,li,[role=row],[role=listitem],article,div,section`)].filter((e) => {
    if (!visible(e) || isOff(e) || (!nav && e.closest(NAV)) || e.matches('input,textarea,label')) return false
    return e.matches('tr,button,a,[role=row],[role=button],[role=link]') ? true : getComputedStyle(e).cursor === 'pointer' && getComputedStyle(e.parentElement!).cursor !== 'pointer'
  })
  // One of a list stands for the list: the same shape and the same parent.
  const kinds = new Map<string, HTMLElement[]>()
  for (const e of all) {
    const k = `${e.tagName}|${e.className}|${e.parentElement?.className ?? ''}`
    kinds.set(k, [...(kinds.get(k) ?? []), e])
  }
  return [...kinds.values()]
    .sort((a, b) => b.length - a.length)
    .flatMap((l) => l.slice(0, per))
    .sort((a, b) => Number(!!a.closest(NAV)) - Number(!!b.closest(NAV)))
    .slice(0, limit)
}

async function rowTo(world: World, env: Env, p: Page, id: string, at: Site['at'], again: () => Promise<void>): Promise<string> {
  await world.router.push(p.path)
  await settled(env)
  const count = pressable(document.body, 14).length
  for (let i = 0; i < count; i++) {
    const e = pressable(document.body, 14)[i]
    if (!e) break
    press(e)
    await frames(2)
    await settled(env, 600)
    // A menu or a dialog may hold the way on.
    if (layer() && at(world.route()) !== id) {
      for (const item of [...layer()!.querySelectorAll<HTMLElement>('a[href],button,[role=menuitem],[role=option]')].filter(visible).slice(0, 6)) {
        press(item)
        await settled(env, 600)
        if (at(world.route()) === id || !layer()) break
      }
    }
    const now = at(world.route())
    if (now === id) return world.path()
    if (now !== p.id || layer()) {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
      layer()?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
      await world.router.push(p.path === world.path() ? '/' : p.path)
      if (world.path() !== p.path) await world.router.push(p.path)
      await settled(env, 600)
      if (layer()) return ''
    }
  }
  return ''
}

// The app's own navigation when it is made of buttons.
async function navButtons(world: World, env: Env, home: Page, at: Site['at'], known: Set<string>, again: () => Promise<void>) {
  const out: [string, string, string][] = []
  await world.router.push(home.path)
  await settled(env)
  const list = () => [...document.querySelectorAll<HTMLElement>(`:is(${NAV}) :is(button,[role=button],[role=link],a:not([href^="#/"]))`)].filter((e) => visible(e) && !isOff(e) && words(e) && !e.getAttribute('aria-haspopup'))
  const names = list().map(words).slice(0, 24)
  for (const name of names) {
    const e = list().find((x) => words(x) === name)
    if (!e) continue
    const section = sectionOf(e)
    press(e)
    await settled(env, 500)
    const id = at(world.route())
    if (id && id !== home.id && !known.has(id) && !out.some((o) => o[0] === id)) out.push([id, linkWords(e) || clean(name), section])
    if (layer() || popups().length) {
      ;(layer() ?? document.body).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
      await frames(2)
    }
    if (world.path() !== home.path) {
      await world.router.push(home.path)
      await settled(env, 500)
    }
  }
  return out
}

// What a page says when the record its address names is not there.
const ABSENT =
  /\b(not found|(couldn|can|could ?no|canno)[\W]?t (find|be found)|(does|did|do)(n.t| not) (exist|work)|no longer (exists?|available|works?)|(is|are)(n.t| not) (available|here)|no such|no [\w ]{2,24} (with|for|by|at|matches) (the |this |that )?(id|code|number|name|link|address)|nothing here|has been (removed|deleted)|may have been)\b/i
export const saysAbsent = (text: string) => ABSENT.test(text)

// An address made of the ids the prototype's own data has. A made-up id shows what the screen says of a record that is not
// there, so the first id that draws something else, and does not say the same in other words, is a real one.
// `files`: what the screen is made of, where its data most likely is. `known`: what the addresses of other screens have
// for a value of the same name.
// What comes of it is the address, and whether the page there is a full one.
async function guess(path: string, env: Env, world: World, id: string, at: Site['at'], files: Set<string>, known: Map<string, Set<string>>, deadline: number) {
  const params = [...path.matchAll(/:(\w+)(?:\([^)]*\))?[?*+]?/g)].map((m) => m[1])
  const fill = (v: string[]) => {
    let n = 0
    return path.replace(/:\w+(\([^)]*\))?[?*+]?/g, () => encodeURIComponent(v[n++]))
  }
  const segs = path.split('/').filter(Boolean)
  const valuesFor = (param: string, last: boolean) => {
    // `/teams/:team/monthly/:month`: what stands before a value, or the value's own name, says what it is an id of.
    const before = segs[segs.findIndex((x) => x.startsWith(`:${param}`)) - 1] ?? ''
    const things = [...new Set([param, before].map((t) => singular(t.replace(/^:/, '')).toLowerCase()))].filter((t) => t.length > 2 && t !== 'id')
    const [own, near, far]: string[][] = [[], [], []]
    for (const [f, src] of Object.entries(env.files)) {
      if (!/\.(ts|js|vue)$/.test(f)) continue
      for (const t of things) for (const m of src.matchAll(new RegExp(`\\b${t}(?:Id|_id)?:\\s*(['"\`])([\\w.@-]{1,40})\\1`, 'gi'))) own.push(m[2])
      // The first record of a list of them, under a name that starts alike: `certificates: [{ id: '3k8r' }]` for
      // `/certifications/:id`.
      for (const t of things) if (t.length > 4) for (const m of src.matchAll(new RegExp(`\\b${t.slice(0, Math.max(5, Math.ceil(t.length * 0.6)))}\\w*(?:\\s*:\\s*[\\w<>. ]+(?:\\[\\])?)?\\s*[:=]\\s*\\[\\s*\\{[^{}]{0,120}?\\b(?:id|slug|key|code)\\s*:\\s*(['"\`])([\\w.@-]{1,40})\\1`, 'gi'))) own.push(m[2])
      const about = files.has(f) || things.some((t) => f.toLowerCase().includes(t) || new RegExp(`\\b${t}s?\\b\\s*[:=]`, 'i').test(src))
      for (const m of src.matchAll(/\b(?:id|slug|key|token|code|name|number):\s*(?:(['"`])([\w.@-]{1,40})\1|(\d+))/g)) (about ? near : far).push(m[2] ?? m[3])
    }
    const some = (list: string[], most: number) => {
      const all = [...new Set(list)]
      return all.filter((_, i) => i < 4 || i % Math.ceil(all.length / most) === 0)
    }
    return [...new Set([...some([...(known.get(param) ?? []), ...(known.get(before) ?? [])], 4), ...some(own, 6), ...some(near, last ? 44 : 8), ...some(far, 6), '1'])].slice(0, last ? 60 : 6)
  }
  // A value the data has under the parameter's own name (`token: 'old-link'` for `/invite/:token`) is a record, however
  // little its page says.
  const own = (v: string) => params[params.length - 1] !== 'id' && Object.values(env.files).some((src) => new RegExp(`\\b${params[params.length - 1]}:\\s*['"\`]${v.replace(/\W/g, '\\$&')}['"\`]`).test(src))
  const values = params.map((p, i) => valuesFor(p, i === params.length - 1))
  // Every value of the last one, for a few of those before it.
  const tries = values.reduce<string[][]>((all, list) => all.flatMap((v) => list.map((x) => [...v, x])), [[]]).slice(0, 90)
  // A page that reads its id once, as it is set up, stays as it was when only the id changes: `away` leaves it first.
  const from = world.path()
  const draw = async (v: string[], away = false) => {
    const to = fill(v)
    if (at(world.router.resolve(to)) !== id) return ''
    if (away) await world.router.push(from).then(() => frames(1))
    await world.router.push(to)
    await settled(env, 400)
    return at(world.route()) === id ? mainText() : ''
  }
  const none = 'no-such-record'
  const nothing = await draw(params.map(() => none))
  const bare = (t: string, v: string[]) => [none, ...v].reduce((said, x) => said.replaceAll(x, ''), t)
  const end = Math.min(deadline, performance.now() + 7000)
  // "Not one of your reports" is no missing record, and no picture of the screen either: a page about a record says more
  // than one that has none to show. Where even a made-up id shows a full page, any other full page will do.
  const full = nothing.length > 240 && !saysAbsent(nothing) ? 0 : nothing.length + 60
  let odd = ''
  let sure = false
  let most = 0
  const look = async (list: string[][], away: boolean) => {
    for (const v of list) {
      if (performance.now() > end) break
      const said = await draw(v, away)
      if (!said || bare(said, v) === bare(nothing, v)) continue
      const absent = saysAbsent(said)
      if (!absent && said.length > full) return fill(v)
      // Nothing may say much more: a short page that says a little more than the empty one can be all there is to a record.
      if (said.length > most && !(odd && absent)) [odd, most, sure] = [fill(v), said.length, own(v[v.length - 1]) || (!absent && said.length > nothing.length + 20)]
    }
    return ''
  }
  const to = (await look(tries, false)) || (!odd && at(world.router.resolve(from)) !== id && (await look(tries.slice(0, 24), true)))
  if (to) return { to, full: true }
  return { to: odd || (at(world.router.resolve(fill(tries[0]))) === id ? fill(tries[0]) : ''), full: sure }
}
