// A prototype may keep every screen behind its first ones: sign in, or set up, and until then each address leads back
// there. The way past is looked for once. Where the prototype has a demo state for who is looking ("View as"), another
// person may be let straight in; else the first screens are gone through, as a new person does.
import { act } from './act'
import { Walker } from './explore'
import type { Site } from './sitemap'
import type { Do } from './types'
import { open, settled, type Env, type Pass } from './worlds'

const TRIES = 8

// The way in that is found by doing: what is done, from which page.
export const through = (env: Env, start: string, did: Do[]): Pass => ({
  start,
  did,
  enter: async (w) => {
    for (const a of did) {
      await act(a, w)
      await settled(env, 900)
    }
  },
})

export async function passFor(env: Env, site: Site): Promise<Pass | null> {
  const wanted = site.hidden.slice(0, 3)
  // How many of the hidden screens can be opened this way.
  const opens = async (pass: Pass | null) => {
    env.pass = pass
    let n = 0
    const world = await open(env, wanted[0].path).catch(() => null)
    if (!world) return 0
    try {
      for (const h of wanted) {
        await world.router.push(h.path)
        await settled(env, 600)
        if (site.at(world.route()) === h.id) n++
      }
    } finally {
      world.end()
      env.pass = null
    }
    return n
  }

  const first = await open(env, '/')
  const states = env.variants?.states().filter((s) => !s.of) ?? []
  first.end()
  let best: { pass: Pass; n: number } | null = null
  const options = states.flatMap((s) => s.options.slice(1).map((o): [string, string] => [s.id, o])).slice(0, TRIES)
  for (const state of options) {
    const n = await opens({ state })
    if (n > (best?.n ?? 0)) best = { pass: { state }, n }
    if (n === wanted.length) break
  }
  if (best) return best.pass

  const world = await open(env, '/')
  const list: Do[] = []
  const start = world.path()
  try {
    const w = new Walker(env, site, world)
    w.take('Start', [], '')
    await w.go(12, () => site.hidden.some((h) => h.id === site.at(world.route())))
    list.push(...w.seen.flatMap((s) => s.do))
  } catch {
  } finally {
    world.end()
  }
  if (!list.length) return null
  const pass = through(env, start, list)
  return (await opens(pass)) ? pass : null
}
