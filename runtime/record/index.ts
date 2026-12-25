// The recorder. Sketch's own browser opens the prototype with `?record=1` (checkd/record-lib.mjs); boot.js compiles it
// and hands it over here instead of showing it. It walks the screens, plays the flows, and leaves what the map needs.
import { pageClass, sheet, SIZE } from './capture'
import { foundFlows } from './explore'
import { passFor } from './gate'
import { writtenFlows } from './flows'
import { pack } from './pictures'
import { siteOf } from './sitemap'
import type { Flow, Recording, Snap } from './types'
import { prepare, type Env } from './worlds'

// `ms` is all the time there is: what is not reached by then is left out, and said so.
// `only: 'flows'` plays the written flows and nothing else, to say whether they work.
export type Options = { ms?: number; only?: 'all' | 'flows' }

export async function record(env: Env, o: Options = {}) {
  const t0 = performance.now()
  const all = o.ms ?? 150000
  const walked = t0 + all * 0.6
  prepare()
  const snaps: Record<string, Snap> = {}
  const keep = (k: string, s: Snap) => (snaps[k] = s)
  const walk = o.only !== 'flows'
  let site = await siteOf(env, walked, keep, walk)
  // Most of the app is behind a first screen: once past it, the walk is done again.
  if (walk && site.hidden.length && (env.pass = await passFor(env, site))) {
    for (const k of Object.keys(snaps)) delete snaps[k]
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
    problems: [...site.problems, ...written.problems],
    unfinished,
    ms: { screens: Math.round(t1 - t0), flows: Math.round(t2 - t1), sheet: Math.round(performance.now() - t2) },
  }
  return { map, snaps, css, fonts, pictures, box: pageClass() }
}
