// The second part of a recording: a still of every option of every set, and of every demo state. The first part (index.ts)
// noted where each was on the page (moments.ts); here that moment is played again with the option or the value chosen.
// What a drawing brings up that nothing had shown before (a set inside an option, a state only a manager has) joins the
// list, until all of it is drawn or looked for.
import type { Declared } from '../variants/recorder'
import { paintOf, zoomOf, type Paint } from '../variants/zoom'
import { act, layer } from './act'
import { still } from './capture'
import { specOf, titleOf } from './explore'
import { through } from './gate'
import { signature } from './look'
import { firstOf, isPlain, linkTo, lookAt, looksOf, Moments, NO_TIME, words, type Chosen, type Known, type LookWork, type Moment, type SetWork } from './moments'
import { locate, pressable, type Site } from './sitemap'
import type { Do, OptionSet, Rect4, Snap, StateLook } from './types'
import { open, settled, type Env, type World } from './worlds'

// What the first part leaves for the second, which runs in a page of its own.
export type Plan = {
  theme: Site['theme']
  themed: boolean | null
  pass: { state: [string, string] } | { start: string; did: Do[] } | null
  // The main screens first.
  screens: { id: string; path: string; file: string }[]
  moments: Moment[]
  known: Record<string, Known>
  states: Record<string, Declared>
  sets: SetWork[]
  looks: LookWork[]
}

// A set that covers more of the window than this is the page.
const WHOLE = 0.45
// Where a set nothing has shown yet is looked for.
const MAX_PLACES = 24
// Most of the time a set is found within seconds, and one that is not cannot be: the prototype never draws it.
const SEARCH = 60_000
const MAX_BESIDE = 20
const LOST = 'No page, click, dialog, role or other option that was tried shows it.'
const BARE = 'It is on the page, but nothing on the page changes with it.'
const UNUSED = 'No page of the prototype uses it.'
const SAME = 'Looks the same as the default'

class Late extends Error {}
type Shot = { snap: Snap; box: Rect4 | null; paint: Paint; sign: number; path: string; top: number; why?: string }

export class Views {
  snaps: Record<string, Snap> = {}
  // Where the set is on each picture that is to have its part taken out.
  crops: Record<string, Rect4> = {}
  private seen: Moments
  private moments: Moment[]
  private site!: { at: (route: any) => string }
  private error = ''
  private signs = new Map<Moment, number>()
  private drawn = new Set<string>()
  unfinished = false

  constructor(
    private env: Env,
    private plan: Plan,
    private end: number,
  ) {
    env.themed = plan.themed
    env.pass = plan.pass && 'did' in plan.pass ? through(env, plan.pass.start, plan.pass.did) : plan.pass
    this.moments = plan.moments
    this.seen = new Moments(env, plan.moments)
    Object.assign(this.seen.sets, plan.known)
    Object.assign(this.seen.states, plan.states)
  }

  get sets(): OptionSet[] {
    return this.plan.sets.map((w) => w.set)
  }
  get states(): StateLook[] {
    return this.plan.looks.map((w) => w.look)
  }

  take() {
    const { snaps, crops } = this
    ;[this.snaps, this.crops] = [{}, {}]
    return { snaps, crops }
  }

  // Each `yield` is a place where what is drawn so far can be taken away.
  async *run() {
    try {
      yield* this.known((m) => !m.did.length)
      yield* this.looks()
      yield* this.tours()
      yield* this.found()
      for (const search of [this.dialogs, this.presses]) {
        for (let was = -1; was !== this.waiting().length && this.waiting().length; ) {
          was = this.waiting().length
          const from = performance.now()
          await search.call(this, from + SEARCH - this.searched)
          this.searched += performance.now() - from
          yield* this.found()
        }
      }
      yield* this.looks()
      yield* this.dull()
    } catch (e) {
      if (!(e instanceof Late)) throw e
      this.unfinished = true
    }
    for (const w of this.waiting()) this.say(w.set, this.unfinished ? NO_TIME : this.used(w) ? LOST : UNUSED)
    for (const { look } of this.plan.looks) if (!this.snaps[look.pic] && !this.drawn.has(look.pic)) look.why ??= NO_TIME
  }

  // ---- What is left, and where it is
  private waiting = () => this.plan.sets.filter((w) => !this.drawn.has(w.set.id))
  private say = (set: OptionSet, why: string) => set.options.forEach((o) => (o.why ??= why))
  private hosts = (file: string) => this.plan.screens.filter((s) => s.file && this.env.variants!.reaches(s.file, file))
  private inApp = (file: string) => this.env.variants!.reaches('src/App.vue', file)
  private used = (w: SetWork) => this.hosts(w.set.file).length > 0 || this.inApp(w.set.file)

  // Every set some moment has, the cheapest moment first.
  private async *known(fits: (m: Moment) => boolean) {
    for (let more = true; more; ) {
      more = false
      for (const w of this.waiting()) {
        const m = firstOf(w.row, this.moments.filter(fits), this.plan.screens)
        if (!m) continue
        more = true
        const tried: Moment[] = []
        // A moment that does not come back when it is played again is no loss while there is another.
        for (let at: Moment | undefined = m; at && tried.length < 3; at = firstOf(w.row, this.moments.filter((o) => fits(o) && !tried.includes(o)), this.plan.screens)) {
          tried.push(at)
          if ((await this.drawSet(w, at)) !== 'none') break
        }
        this.drawn.add(w.set.id)
        yield
      }
    }
  }

  // Those that show nothing where they are, but do with another option, or change something else on the page.
  private async *bare() {
    for (const w of this.waiting()) {
      const m = firstOf(w.row, this.moments.filter((o) => !this.once(`${this.moments.indexOf(o)} ${w.row}`, false)), this.plan.screens, 'bare')
      if (!m) continue
      this.once(`${this.moments.indexOf(m)} ${w.row}`)
      if ((await this.drawSet(w, m, true)) === 'good') this.drawn.add(w.set.id)
      yield
    }
  }
  // One may bring up the next: a set that only shows in an option of another.
  private async *found() {
    for (let was = -1; was !== this.waiting().length + this.moments.length; ) {
      was = this.waiting().length + this.moments.length
      yield* this.known(() => true)
      yield* this.bare()
    }
  }

  // ---- One world, brought to a moment
  private async stage(m: Moment, chosen: Chosen = {}): Promise<World> {
    if (performance.now() > this.end) throw new Late()
    const v = this.env.variants!
    const world = await open(this.env, this.without(m.start, { ...m.values, ...chosen.values }), () => {
      for (const [row, value] of Object.entries({ ...m.picks, ...chosen.picks })) v.choose(row, value)
      for (const [id, value] of Object.entries({ ...m.values, ...chosen.values })) v.set(id, value)
    })
    this.site ??= locate(world)
    try {
      for (const a of m.did) {
        await act(a, world)
        await settled(this.env, 900)
      }
      const dialog = chosen.dialog ?? m.dialog
      if (dialog >= 0) {
        v.dialogs()[dialog]?.()
        await settled(this.env)
      }
      return world
    } catch (e) {
      world.end()
      throw e
    }
  }
  // An address that names a state wins over what is set here.
  private without = (path: string, values: Record<string, string>) => Object.keys(values).reduce((at, id) => linkTo(at, 's', this.seen.states[id]?.key ?? ''), path)
  // What this place has that no other had.
  private note(world: World, m: Moment, chosen: Chosen) {
    const all = { picks: { ...m.picks, ...chosen.picks }, values: { ...m.values, ...chosen.values }, dialog: chosen.dialog ?? m.dialog, under: words(m.under, chosen.under ?? '') }
    this.seen.list = []
    this.seen.note(world, all)
    for (const found of this.seen.at(this.site)) {
      this.moments.push(found)
      this.plan.looks.push(...looksOf(found, this.seen.states, this.plan.sets, this.plan.looks))
    }
  }

  // ---- A set
  private async drawSet({ row, set }: SetWork, m: Moment, quiet = false): Promise<'none' | 'alike' | 'good'> {
    const options = [...set.options].sort((a, b) => Number(b.isDefault) - Number(a.isDefault))
    const shots = new Map<string, Shot>()
    const shoot = async (top: number | null) => {
      for (const o of options) shots.set(o.value, await this.shootOption(row, o.value, o.label, m, top))
    }
    await shoot(null)
    const known = this.seen.sets[row]
    const boxes = () => [...shots.values()].flatMap((s) => (s.box ? [s.box] : []))
    // Below the fold, or part of it is: every option again, scrolled so that the tallest shows, and all to one height. One
    // that is the page stays at the top of it, unless none of it shows there: its tall picture has the rest.
    const page = known.page || boxes().some((b) => b[2] * b[3] > WHOLE * innerWidth * innerHeight)
    const cutOff = boxes().some((b) => b[1] < 0 || b[1] + b[3] > innerHeight) && boxes().some((b) => b[1] > (page ? 0.8 * innerHeight : 80))
    const tallest = Math.max(0, ...boxes().map((b) => b[3]))
    if (cutOff) await shoot(tallest > innerHeight - 160 ? 72 : Math.round((innerHeight - tallest) / 2))
    const good = [...shots.values()].filter((s) => !s.why)
    const differ = good.some((s) => s.sign !== good[0].sign)
    if (quiet && !differ) return 'alike'

    Object.assign(set, { screen: m.screen, under: m.under, page: known.path, key: known.key, part: known.page ? null : partOf(boxes(), good.map((s) => s.paint)) })
    for (const o of set.options) {
      const s = shots.get(o.value)!
      delete o.why
      delete this.snaps[o.pic]
      delete this.crops[o.pic]
      if (s.path) o.path = s.path
      if (s.why) o.why = s.why
      else this.snaps[o.pic] = s.snap
      if (!s.why && set.part) this.crops[o.pic] = set.part
    }
    if (!good.length) return 'none'
    if (!quiet && !differ && good.length > 1) this.plain.push({ row, set })
    return differ ? 'good' : 'alike'
  }
  // Sets whose options all looked the same where they were drawn.
  private plain: SetWork[] = []

  private async shootOption(row: string, value: string, label: string, m: Moment, top: number | null): Promise<Shot> {
    const v = this.env.variants!
    const chosen = { picks: { [row]: value }, under: `In ${label}` }
    const on = () => v.mounted().filter((s) => s.row === row).sort((a, b) => Number(b.shows) - Number(a.shows))[0]
    let world: World | null = null
    let why = ''
    try {
      world = await this.stage(m, chosen).catch((e) => {
        if (e instanceof Late) throw e
        return null
      })
      if (!world || on()?.current !== value) {
        // With the option there from the start the way to it is another one. So it is picked once there.
        world?.end()
        world = await this.stage(m)
        v.pick(row, value)
        await settled(this.env)
      }
      const set = on()
      if (set?.current !== value) why = 'It goes away as soon as it is chosen.'
      const failed = document.querySelector<HTMLElement>('[data-variant-failed]')
      if (failed?.dataset.variantFailed === value) why = failed.innerText.trim()
      if (set && top !== null) scrollTo(set.elements, top)
      const box = set ? boxOf(set.elements) : null
      const error = world.error() === this.error ? '' : world.error()
      if (!why && error && !box && !document.getElementById('app')!.firstElementChild) why = `It has an error: ${error}`
      this.note(world, m, chosen)
      this.env.quiet()
      const [paint, sign] = [paintOf(document.documentElement, set?.elements ?? []), signature()]
      return { snap: await still(this.env), box, paint, sign, path: this.address(world, { ...m.picks, ...chosen.picks }), top: scrollY, ...(why ? { why } : {}) }
    } catch (e: any) {
      if (e instanceof Late) throw e
      return { snap: { html: '', scroll: [] }, box: null, paint: { w: 0, h: 0, items: [], own: 0 }, sign: 0, path: '', top: 0, why: `It could not be drawn: ${e?.message ?? e}` }
    } finally {
      this.error = world?.error() ?? this.error
      world?.end()
    }
  }

  private address(world: World, picks: Record<string, string>) {
    const at = (path: string, [row, value]: [string, string]) => {
      const set = this.plan.sets.find((w) => w.row === row)?.set
      return !set || set.options.some((o) => o.value === value && o.isDefault) ? path : linkTo(path, 'v', this.seen.sets[row]?.key ?? set.key, value)
    }
    return Object.entries(picks).reduce(at, world.path())
  }

  // ---- Demo states
  private async *looks() {
    for (const w of this.plan.looks) {
      if (this.drawn.has(w.look.pic)) continue
      await this.drawLook(w)
      this.drawn.add(w.look.pic)
      yield
    }
  }
  private async drawLook({ id, moment: m, look }: LookWork) {
    const owner = look.set ? this.plan.sets.find((w) => w.set.id === look.set) : undefined
    // One of an option: where that option is drawn.
    const at = owner ? this.optionAt(owner, look.of!, m) : m
    const chosen = { values: { [id]: look.option }, under: inState(look) }
    const now = () => this.env.variants!.states().find((o) => o.id === id)?.value
    let world: World | null = null
    try {
      const base = this.signs.get(at) ?? (await this.signOf(at))
      this.signs.set(at, base)
      world = await this.stage(at, chosen).catch((e) => {
        if (e instanceof Late) throw e
        return null
      })
      if (!world) {
        world = await this.stage(at)
        this.env.variants!.set(id, look.option)
        await settled(this.env)
      }
      this.env.quiet()
      look.path = now() === undefined ? look.path : world.path()
      if (look.set && owner) look.screen = owner.set.screen
      if (signature() === base) look.why = SAME
      else this.snaps[look.pic] = await still(this.env)
      this.note(world, at, chosen)
    } catch (e: any) {
      if (e instanceof Late) throw e
      look.why = `It could not be drawn: ${e?.message ?? e}`
    } finally {
      world?.end()
    }
  }
  private optionAt({ row }: SetWork, value: string, m: Moment): Moment {
    return { ...m, picks: { ...m.picks, [row]: value } }
  }
  private async signOf(m: Moment, bars = true) {
    const world = await this.stage(m)
    try {
      return signature(bars)
    } finally {
      world.end()
    }
  }

  // A state of the whole app (Role) on the other screens, where the page itself differs, not only the app's own bars.
  // One walk through the screens for each of its options, against the same walk without it.
  private async *tours() {
    const app = [...new Map(this.plan.looks.filter((w) => w.look.app).map((w) => [w.id, w])).values()]
    if (!app.length || this.plan.screens.length < 2) return
    const base = new Map<string, number>()
    await this.tour({}, (id) => void base.set(id, signature(false)))
    for (const { id, look } of app) {
      const s = this.seen.states[id]
      for (const option of s.options) {
        if (option === s.value) continue
        const made: LookWork[] = []
        await this.tour({ [id]: option }, async (screen, world) => {
          if (screen === look.screen || signature(false) === base.get(screen)) return
          const at = this.plan.screens.find((o) => o.id === screen)!
          const m = { screen, start: at.path, did: [], picks: {}, values: {}, dialog: -1, under: '', rows: [], bare: [], states: [] }
          const w = lookAt(m, s, true, option, `st:${screen}:${look.pic.split(':')[2]}:${this.plan.looks.find((o) => o.id === id && o.look.option === option)!.look.pic.split(':')[3]}`)
          w.look.path = world.path()
          this.snaps[w.look.pic] = await still(this.env)
          this.drawn.add(w.look.pic)
          this.note(world, m, { values: { [id]: option }, under: inState(w.look) })
          made.push(w)
        })
        this.plan.looks.push(...made)
        yield
      }
    }
  }
  private async tour(values: Record<string, string>, see: (screen: string, world: World) => void | Promise<void>) {
    let world: World | null = null
    try {
      for (const s of this.plan.screens) {
        const [id, path] = [s.id, this.without(s.path, values)]
        if (performance.now() > this.end) throw new Late()
        // Something left open covers the next page.
        if (world && layer()) world = (world.end(), null)
        if (!world) world = await open(this.env, path, () => Object.entries(values).forEach((v) => this.env.variants!.set(...v)))
        else {
          await world.router.push(path)
          await settled(this.env, 900)
        }
        ;[world.start, world.did] = [path, []]
        this.env.quiet()
        // Sent to another screen: that one is looked at by itself.
        if (this.site.at(world.route()) === id) await see(id, world)
      }
    } finally {
      world?.end()
    }
  }

  // ---- Looking for what no moment has
  private tried = new Set<string>()
  private searched = 0
  // True when this was done before.
  private once(what: string, mark = true) {
    const was = this.tried.has(what)
    if (mark) this.tried.add(what)
    return was
  }
  // Each page that can draw it, with each of its closed dialogs held open in turn.
  private async dialogs(until: number) {
    for (const m of this.places()) {
      if (this.once(`dialogs ${keyOf(m)}`)) continue
      let count = 1
      for (let i = 0; i < count && performance.now() < until && this.missing(m).length; i++) {
        const world = await this.stage(m).catch(late)
        if (!world) break
        try {
          const all = this.env.variants!.dialogs()
          count = Math.min(all.length, 12)
          if (!all[i]) break
          all[i]()
          await settled(this.env)
          const title = layer() && titleOf(layer()!)
          this.note(world, m, { dialog: i, under: title ? `In ${title}` : '' })
        } finally {
          world.end()
        }
      }
    }
  }
  // Each page that can draw it, with each thing on it pressed: a tab, a menu, a button.
  private async presses(until: number) {
    for (const m of this.places()) {
      if (this.once(`presses ${keyOf(m)}`)) continue
      let world: World | null = null
      let [look, count] = [0, 1]
      try {
        for (let i = 0; i < count && performance.now() < until && this.missing(m).length; i++) {
          world ??= await this.stage(m).catch(late)
          if (!world) break
          look ||= signature()
          const all = pressable(document.body, 80, 4, true)
          count = all.length
          const spec = all[i] && !all[i].closest('a[href]') && specOf(all[i])
          if (!spec) continue
          await act(spec, world).catch(() => {})
          await settled(this.env, 900)
          this.note(world, m, {})
          // One that changed nothing leaves the page as good as new.
          if (signature() === look) world.did = [...m.did]
          else [world, look] = [(world.end(), null), 0]
        }
      } finally {
        world?.end()
      }
    }
  }
  // The pages as they open that can draw something still missing, then the same in each of their states and as each role.
  // The first of every set, then the second of every set: one that nothing shows does not use up the time of the rest.
  private places(): Moment[] {
    const { screens } = this.plan
    const each = this.waiting().map(({ set }) => {
      const can = this.inApp(set.file) ? screens.slice(0, 2) : this.hosts(set.file)
      const plain = can.flatMap((s) => this.moments.find((m) => m.screen === s.id && isPlain(m)) ?? [])
      return [...plain, ...plain.flatMap((m) => this.inStates(m))]
    })
    const turns = Array.from({ length: Math.max(0, ...each.map((l) => l.length)) }, (_, i) => each.flatMap((l) => l[i] ?? []))
    return [...new Map(turns.flat().map((m) => [keyOf(m), m])).values()].slice(0, MAX_PLACES)
  }
  // A place in each state of its page and of the app, and as each role.
  private inStates(m: Moment): Moment[] {
    const looks = this.plan.looks.filter(({ look }) => !look.set && (look.app || look.screen === m.screen))
    const values = new Map(looks.map((w) => [`${w.id} ${w.look.option}`, w]))
    return [...values.values()].map(({ id, look }) => ({ ...m, values: { ...m.values, [id]: look.option }, under: words(m.under, inState(look)) }))
  }
  private missing = (m: Moment) =>
    this.waiting().filter((w) => !this.moments.some((o) => o.rows.includes(w.row) || o.bare.includes(w.row)) && (this.inApp(w.set.file) || this.hosts(w.set.file).some((s) => s.id === m.screen)))

  // Sets whose options all look the same where they are: once more where something else is on the page, then in each state
  // and beside each option of the other sets there (what one changes may only show to a manager, or in one layout).
  private async *dull() {
    const { moments } = this
    const bare = this.waiting().filter((w) => moments.some((m) => m.bare.includes(w.row)))
    for (const w of [...this.plain, ...bare]) {
      const at = firstOf(w.row, moments, this.plan.screens) ?? firstOf(w.row, moments, this.plan.screens, 'bare')!
      const others = moments.filter((m) => m !== at && (m.rows.includes(w.row) || m.bare.includes(w.row))).slice(0, 3)
      for (const m of [...others, ...this.beside(w, at)].slice(0, MAX_BESIDE)) {
        if ((await this.drawSet(w, m, true)) !== 'good') continue
        this.drawn.add(w.set.id)
        break
      }
      yield
    }
    for (const w of bare) if (!this.drawn.has(w.set.id)) this.say(w.set, BARE)
  }
  private beside(w: SetWork, at: Moment): Moment[] {
    const there = new Set([...at.rows, ...at.bare, ...this.moments.filter((m) => m.start === at.start && !m.did.length).flatMap((m) => [...m.rows, ...m.bare])])
    const picked = this.plan.sets
      .filter((o) => o !== w && there.has(o.row))
      .flatMap((o) => o.set.options.filter((p) => !p.isDefault).map((p) => ({ ...at, picks: { ...at.picks, [o.row]: p.value }, under: words(at.under, `In ${p.label}`) })))
    return [...this.inStates(at), ...picked]
  }
}

const inState = (look: StateLook) => (look.kind === 'role' ? `Seen as ${look.option}` : `${look.name}: ${look.option}`)
const keyOf = (m: Moment) => JSON.stringify([m.start, m.values])
const late = (e: unknown) => {
  if (e instanceof Late) throw e
  return null
}

// ---- Boxes, in the window's own pixels
type Side = { left: number; top: number; right: number; bottom: number }
function boxOf(els: Element[]): Rect4 | null {
  const rects = els.flatMap(boxesOf)
  if (!rects.length) return null
  const [x, y] = [Math.min(...rects.map((r) => r.left)), Math.min(...rects.map((r) => r.top))]
  return [Math.floor(x), Math.floor(y), Math.ceil(Math.max(...rects.map((r) => r.right)) - x), Math.ceil(Math.max(...rects.map((r) => r.bottom)) - y)]
}

// One without a box of its own (display: contents) is as large as what is in it.
function boxesOf(e: Element): Side[] {
  const r = e.getBoundingClientRect()
  return r.width && r.height ? [r] : [...e.children].flatMap(boxesOf)
}

// Scrolls what it is in so that the top of it is `top` from the window's.
function scrollTo(els: Element[], top: number) {
  const box = boxOf(els)
  const e = els.find((o) => boxesOf(o).length)
  if (!box || !e) return
  let by = box[1] - top
  for (let a = e.parentElement; a && Math.abs(by) > 1; a = a.parentElement) {
    if (a !== document.scrollingElement && !/auto|scroll/.test(getComputedStyle(a).overflowY)) continue
    const was = a.scrollTop
    a.scrollTop += by
    by -= a.scrollTop - was
  }
}

// The one box all options are compared in: what any of them takes. Where none takes any, or all are alike in their own box,
// what they change elsewhere on the page (variants/zoom.ts).
function partOf(boxes: Rect4[], paints: Paint[]): Rect4 | null {
  const cut = (x0: number, y0: number, x1: number, y1: number): Rect4 | null => {
    const [l, t, r, b] = [Math.max(0, x0), Math.max(0, y0), Math.min(innerWidth, x1), Math.min(innerHeight, y1)]
    return r - l < 4 || b - t < 4 || (r - l) * (b - t) > WHOLE * innerWidth * innerHeight ? null : [l, t, r - l, b - t]
  }
  const zoom = paints.length > 1 && zoomOf(paints, paints[0])
  if (zoom) {
    const page = document.documentElement.getBoundingClientRect()
    return cut(zoom.x, zoom.y + page.top, zoom.x + zoom.w, zoom.y + page.top + zoom.h)
  }
  if (!boxes.length) return null
  return cut(Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[0] + b[2])), Math.max(...boxes.map((b) => b[1] + b[3])))
}
