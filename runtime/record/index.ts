// The recorder. Sketch's own browser opens the prototype with `?record=1` (checkd/record-lib.mjs); boot.js compiles it
// and hands it over here instead of showing it. It walks the screens, plays the flows, and leaves what the map needs.
import { pageClass, sheet, SIZE } from './capture'
import { foundFlows } from './explore'
import { passFor } from './gate'
import { writtenFlows } from './flows'
import { pack } from './pictures'
import { siteOf, type Site } from './sitemap'
import { looksOf, Moments, setsOf } from './moments'
import type { Flow, Recording, Snap } from './types'
import { Views, type Plan } from './views'
import { prepare, type Env } from './worlds'

// `ms` is all the time there is: what is not reached by then is left out, and said so.
// `only: 'flows'` plays the written flows and nothing else, to say whether they work.
export type Options = { ms?: number; only?: 'all' | 'flows' }

export async function record(env: Env, o: Options = {}) {
  const t0 = performance.now()
  const all = o.ms ?? 150000
  const walked = t0 + all * 0.6
  prepare()
  let moments = new Moments(env)
  const noted = () => (moments = new Moments(env))
  env.saw = (world) => moments.note(world)
  const snaps: Record<string, Snap> = {}
  const keep = (k: string, s: Snap) => (snaps[k] = s)
  const walk = o.only !== 'flows'
  let site = await siteOf(env, walked, keep, walk)
  // Most of the app is behind a first screen: once past it, the walk is done again.
  if (walk && site.hidden.length && (env.pass = await passFor(env, site))) {
    for (const k of Object.keys(snaps)) delete snaps[k]
    noted()
    site = await siteOf(env, walked, keep)
  }
  const t1 = performance.now()
  let unfinished = t1 > walked
  // A written flow does everything itself, the sign-in too, so it plays the same here and in an agent's check.
  const pass = env.pass
  env.pass = null
  const written = await writtenFlows(env, site, t0 + all, keep)
  env.pass = pass
  const flows: Flow[] = written.flows.length || !walk ? written.flows : await foundFlows(env, site, t0 + all, keep)
  const t2 = performance.now()
  unfinished ||= t2 > t0 + all
  // A flow that was not kept leaves its stills behind.
  const names = new Set(flows.flatMap((f) => f.steps.map((_, i) => `flow:${f.id}:${i}`)))
  for (const k of Object.keys(snaps)) if (k.startsWith('flow:') && !names.has(k)) delete snaps[k]
  const { css: full, fonts } = walk ? await sheet(Object.values(snaps)) : { css: '', fonts: '' }
  const { css, pictures } = walk ? await pack(snaps, full) : { css: '', pictures: [] }
  const plan = walk ? planOf(env, site, moments) : null
  const map: Recording = {
    v: 1,
    size: SIZE(),
    title: env.title,
    theme: site.theme,
    home: site.home,
    screens: site.screens,
    areas: site.areas,
    links: site.links,
    flows,
    sets: plan?.sets.map((w) => w.set) ?? [],
    states: plan?.looks.map((w) => w.look) ?? [],
    ...(plan?.sets.length || plan?.looks.length ? { pending: true } : {}),
    problems: [...site.problems, ...written.problems],
    unfinished,
    ms: { screens: Math.round(t1 - t0), flows: Math.round(t2 - t1), sheet: Math.round(performance.now() - t2) },
  }
  return { map, snaps, css, fonts, pictures, box: pageClass(), ...(map.pending ? { plan } : {}) }
}

// ---- The second part: options and states, in a page of its own (views.ts)
function planOf(env: Env, site: Site, noted: Moments): Plan {
  // Home, then the app's main screens and what is under each.
  const order = site.areas.flatMap((a) => a.ids)
  const screens = order.map((id) => site.screens.find((s) => s.id === id)!).filter((s) => !s.problem).map(({ id, path }) => ({ id, path, file: site.files[id] ?? '' }))
  const place = (id: string) => order.indexOf(id) + 1 || 1e6
  const moments = noted.at(site).filter((m) => m.screen).sort((a, b) => a.did.length - b.did.length || place(a.screen) - place(b.screen))
  const sets = setsOf(env, moments, noted.sets, screens, site.files)
  const looks: Plan['looks'] = []
  for (const m of moments) looks.push(...looksOf(m, noted.states, sets, looks))
  const pass = env.pass && 'did' in env.pass ? { start: env.pass.start, did: env.pass.did } : (env.pass ?? null)
  return { theme: site.theme, themed: env.themed ?? null, pass, screens, moments, known: noted.sets, states: noted.states, sets, looks }
}

// Stills are handed over a few dozen at a time, each lot with the sheet it needs: their pictures are taken while the next
// are drawn, and what is made before the time is up is kept.
const LOT = 40
const LOT_SIZE = 5_000_000
let going: { views: Views; run: AsyncGenerator<void> } | null = null

export async function views(env: Env, o: { plan?: Plan; ms?: number }) {
  if (o.plan) {
    prepare()
    const views = new Views(env, o.plan, performance.now() + (o.ms ?? 120000))
    going = { views, run: views.run() }
  }
  const { views: v, run } = going!
  let done = false
  const heavy = () => Object.values(v.snaps).reduce((n, s) => n + s.html.length + (s.dark?.length ?? 0), 0) > LOT_SIZE
  while (!done && Object.keys(v.snaps).length < LOT && !heavy()) done = !!(await run.next()).done
  const { snaps, crops } = v.take()
  const { css: full, fonts } = await sheet(Object.values(snaps))
  const { css, pictures } = await pack(snaps, full)
  return { snaps, crops, css, fonts, pictures, box: pageClass(), sets: v.sets, states: v.states, unfinished: v.unfinished, done }
}
