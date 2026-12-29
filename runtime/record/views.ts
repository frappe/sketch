// The second part of a recording: a still of every option of every set, and of every demo state. The first part (index.ts)
// noted where each was on the page (moments.ts); here that moment is played again with the option or the value chosen.
// What a drawing brings up that nothing had shown before (a set inside an option, a state only a manager has) joins the
// list, until all of it is drawn or looked for.
import type { Declared } from '../variants/recorder'
import { paintOf, type Paint } from '../variants/zoom'
import { act, labelFor, layer, popups, visible } from './act'
import { linkTo } from './address'
import { boxOf, isWhole, partsOf, scrollTo } from './boxes'
import { OWN, still } from './capture'
import { cardOf } from './cards'
import { specOf, titleOf } from './explore'
import { through } from './gate'
import { signature } from './look'
import { firstOf, isPlain, lookAt, looksOf, Moments, NO_TIME, words, type Chosen, type Known, type LookWork, type Moment, type SetWork } from './moments'
import { locate, NAV, pressable, type Site } from './sitemap'
import type { Crop, Do, OptionSet, Reason, Rect4, Snap, StateLook } from './types'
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

// Where a set nothing has shown yet is looked for.
const MAX_PLACES = 24
// Most of the time a set is found within seconds, and one that is not cannot be: the prototype never draws it.
const SEARCH = 90_000
const MAX_BESIDE = 20
const MAX_DIALOGS = 12
// How many presses after each other lead to one.
const DEEP = 2
const LOST = 'No page shows it. It may be switched off, or only left in the code.'
const BARE = 'It is on the page, but nothing on the page changes with it.'
const UNUSED = 'No page of the prototype uses it.'
const SAME = 'Looks the same as the default'

class Late extends Error {}
type Shot = { snap: Snap; box: Rect4 | null; card?: Rect4 | null; paint: Paint; sign: number; path: string; live: boolean; top: number; why?: string }

export class Views {
  snaps: Record<string, Snap> = {}
  // Each picture that is to have a part taken out.
  crops: Record<string, Crop> = {}
  private seen: Moments
  private moments: Moment[]
  private site!: { at: (route: any) => string }
  private error = ''
  // How each moment looks as it is, and the states it has.
  private bases = new Map<Moment, { sign: number; states: Declared[] }>()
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
      const until = performance.now() + SEARCH
      for (let was = -1; was !== this.waiting().length && this.waiting().length; ) {
        was = this.waiting().length
        await this.search(until)
        yield* this.found()
      }
      yield* this.looks()
      yield* this.dull()
    } catch (e) {
      if (!(e instanceof Late)) throw e
      this.unfinished = true
    }
    for (const w of this.waiting()) {
      if (this.unfinished) this.say(w.set, NO_TIME)
      else this.say(w.set, this.used(w) ? LOST : UNUSED, 'no-page')
    }
    for (const { look } of this.plan.looks) if (!this.snaps[look.pic] && !this.drawn.has(look.pic)) look.why ??= NO_TIME
  }

  // ---- What is left, and where it is
  private waiting = () => this.plan.sets.filter((w) => !this.drawn.has(w.set.id))
  private say = (set: OptionSet, why: string, reason?: Reason) => {
    for (const o of set.options) if (!o.why) Object.assign(o, { why, reason })
  }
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
      // Some prototypes send whoever comes in to one page, and let them go where they like from there.
      if (this.site.at(world.router.resolve(world.start)) !== this.site.at(world.route())) {
        await world.router.push(world.start)
        await settled(this.env, 900)
      }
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
    // that is the page stays at the top of it, unless none of it shows there: enlarged, it scrolls.
    const page = known.page || boxes().some((b) => isWhole(b[2], b[3]))
    const cutOff = boxes().some((b) => b[1] < 0 || b[1] + b[3] > innerHeight) && boxes().some((b) => b[1] > (page ? 0.8 * innerHeight : 80))
    const tallest = Math.max(0, ...boxes().map((b) => b[3]))
    if (cutOff) await shoot(tallest > innerHeight - 160 ? 72 : Math.round((innerHeight - tallest) / 2))
    const good = [...shots.values()].filter((s) => !s.why)
    const differ = good.some((s) => s.sign !== good[0].sign)
    if (quiet && !differ) return 'alike'

    const { part, own } = known.page ? { part: null, own: null } : partsOf(good.map((s) => s.box), good.map((s) => s.paint))
    Object.assign(set, { screen: m.screen, under: m.under, page: known.path, key: known.key, part })
    for (const o of set.options) {
      const s = shots.get(o.value)!
      delete o.why
      delete o.reason
      delete o.part
      delete o.card
      delete this.snaps[o.pic]
      delete this.crops[o.pic]
      if (s.path) o.path = s.path
      o.live = s.live
      if (s.why) {
        o.why = s.why
        continue
      }
      this.snaps[o.pic] = s.snap
      if (!part) continue
      const at = own?.[good.indexOf(s)]
      if (at) o.part = at
      // Cut off by the edge of the window, it is no whole card.
      const card = at && s.card && String(at) === String(s.box)
      if (card) o.card = s.card!
      this.crops[o.pic] = at ? { at, size: [part[2], part[3]], ...(card ? { card } : {}) } : { at: part }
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
      let live = byAddress(m)
      if (!world || on()?.current !== value) {
        live = false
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
      const own = set ? [...set.elements, ...(m.pressed ? popups() : [])] : []
      const box = boxOf(own)
      // The picture of its part shows these and not what is around them (checkd/record-lib.mjs).
      for (const e of own) e.setAttribute(OWN, '')
      const error = world.error() === this.error ? '' : world.error()
      if (!why && error && !box && !document.getElementById('app')!.firstElementChild) why = `It has an error: ${error}`
      this.note(world, m, chosen)
      this.env.quiet()
      const [paint, sign] = [paintOf(document.documentElement, set?.elements ?? []), signature()]
      // It marks what the still is to be drawn with.
      const card = why ? null : await cardOf(own, this.env)
      return { snap: await still(this.env), box, card, paint, sign, path: this.address(world, { ...m.picks, ...chosen.picks }), live, top: scrollY, ...(why ? { why } : {}) }
    } catch (e: any) {
      if (e instanceof Late) throw e
      return { snap: { html: '', scroll: [] }, box: null, paint: { w: 0, h: 0, items: [], own: 0 }, sign: 0, path: '', live: false, top: 0, why: `It could not be drawn: ${e?.message ?? e}` }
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
  private async drawLook(w: LookWork) {
    const { moment: m, look } = w
    const owner = look.set ? this.plan.sets.find((o) => o.set.id === look.set) : undefined
    // One of an option: where that option is drawn.
    const at = owner ? this.optionAt(owner, look.of!, m) : m
    const v = this.env.variants!
    let world: World | null = null
    try {
      const base = this.bases.get(at) ?? (await this.baseOf(at))
      this.bases.set(at, base)
      // Come upon from another page, it was that page's: opened by its own address it has one of its own.
      const { key } = this.seen.states[w.id]
      if (!base.states.some((s) => s.id === w.id)) w.id = base.states.find((s) => s.key === key)?.id ?? w.id
      this.seen.states[w.id] ??= base.states.find((s) => s.id === w.id)!
      const chosen = { values: { [w.id]: look.option }, under: inState(look) }
      world = await this.stage(at, chosen).catch(late)
      look.live = byAddress(at)
      // Some pages only hear of it when it changes, as it does when a person picks it.
      if (!world || signature() === base.sign) {
        world?.end()
        world = await this.stage(at)
        v.set(w.id, look.option)
        await settled(this.env)
        w.live = signature() !== base.sign
        look.live = false
      }
      this.env.quiet()
      look.path = v.states().some((s) => s.id === w.id) ? this.address(world, at.picks) : look.path
      if (!/[?&]s=/.test(look.path)) look.live = false
      if (owner) look.screen = owner.set.screen
      if (signature() === base.sign) Object.assign(look, { why: SAME, reason: 'same' })
      else this.snaps[look.pic] = await still(this.env)
      this.note(world, at, chosen)
    } catch (e: any) {
      if (e instanceof Late) throw e
      Object.assign(look, { why: `It could not be drawn: ${e?.message ?? e}`, reason: undefined })
    } finally {
      world?.end()
    }
  }
  private optionAt({ row }: SetWork, value: string, m: Moment): Moment {
    return { ...m, picks: { ...m.picks, [row]: value } }
  }
  private async baseOf(m: Moment) {
    const world = await this.stage(m)
    try {
      return { sign: signature(), states: this.env.variants!.states() }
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
        const own = this.plan.looks.find((o) => o.id === id && o.look.option === option)!
        await this.tour({ [id]: option }, async (screen, world) => {
          if (screen === look.screen || signature(false) === base.get(screen)) return
          const at = this.plan.screens.find((o) => o.id === screen)!
          const m = { screen, start: at.path, did: [], picks: {}, values: {}, dialog: -1, under: '', rows: [], bare: [], states: [] }
          const w = lookAt(m, s, true, option, `st:${screen}:${own.look.pic.split(':').slice(2).join(':')}`)
          w.look.path = world.path()
          this.snaps[w.look.pic] = await still(this.env)
          this.drawn.add(w.look.pic)
          this.note(world, m, { values: { [id]: option }, under: inState(w.look) })
          made.push(w)
        }, own.live)
        this.plan.looks.push(...made)
        yield
      }
    }
  }
  private async tour(values: Record<string, string>, see: (screen: string, world: World) => void | Promise<void>, live = false) {
    let world: World | null = null
    const choose = () => Object.entries(values).forEach((v) => this.env.variants!.set(...v))
    try {
      for (const s of this.plan.screens) {
        const [id, path] = [s.id, this.without(s.path, values)]
        if (performance.now() > this.end) throw new Late()
        // Something left open covers the next page.
        if (world && layer()) world = (world.end(), null)
        if (!world) {
          world = await open(this.env, path, live ? undefined : choose)
          if (live) choose()
          if (live) await settled(this.env)
        } else {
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
  // True when this was done before.
  private once(what: string, mark = true) {
    const was = this.tried.has(what)
    if (mark) this.tried.add(what)
    return was
  }
  // Each page that can draw it, first with its closed dialogs held open, then with what is on it pressed. Then what that
  // brought up, with what is new there: a row that opens a record, and a tab of it.
  private async search(until: number) {
    const places = this.places()
    for (const m of places) {
      if (performance.now() > until) return
      if (this.once(`search ${keyOf(m)}`)) continue
      if (!m.did.length) await this.dialogs(m, until)
      places.push(...(await this.presses(m, until)))
    }
  }
  private async dialogs(m: Moment, until: number) {
    let count = 1
    for (let i = 0; i < count && performance.now() < until && this.missing(m).length; i++) {
      const world = await this.stage(m).catch(late)
      if (!world) break
      try {
        const all = this.env.variants!.dialogs()
        count = Math.min(all.length, MAX_DIALOGS)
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
  // Every tab, and each kind of other thing (a menu, a button), once for a screen. Gives the places it led to.
  private async presses(m: Moment, until: number): Promise<Moment[]> {
    const led: Moment[] = []
    let world: World | null = null
    let [look, count] = [0, 1]
    try {
      for (let i = 0; i < count && performance.now() < until && this.missing(m).length; i++) {
        world ??= await this.stage(m).catch(late)
        if (!world) break
        look ||= signature()
        const all = [...[...document.querySelectorAll<HTMLElement>('[role=tab]')].filter(visible), ...pressable(document.body, 80, 4, true)]
        count = all.length
        const spec = all[i] && !all[i].closest('a[href]') && specOf(all[i])
        if (!spec || this.once(`press ${all[i].closest(NAV) ? '' : m.screen} ${JSON.stringify(spec)}`)) continue
        await act(spec, world).catch(() => {})
        await settled(this.env, 900)
        this.note(world, m, {})
        // One that changed nothing leaves the page as good as new.
        if (signature() === look) world.did = [...m.did]
        else {
          if (m.did.length < DEEP) led.push({ ...m, screen: this.site.at(world.route()), did: [...world.did] })
          ;[world, look] = [(world.end(), null), 0]
        }
      }
    } finally {
      world?.end()
    }
    return led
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
    this.waiting().filter((w) => !this.moments.some((o) => o.rows.includes(w.row)) && (this.inApp(w.set.file) || this.hosts(w.set.file).some((s) => s.id === m.screen)))

  // Sets whose options all look the same where they are: once more with the set itself pressed (a button and its menu) or,
  // where none of it shows, a dialog of the page open (it may be that dialog), then where something else is on the page,
  // then in each state and beside each option of the other sets there (what one changes may only show to a manager).
  private async *dull() {
    const { moments } = this
    const bare = this.waiting().filter((w) => moments.some((m) => m.bare.includes(w.row)))
    for (const w of [...this.plain, ...bare]) {
      const at = firstOf(w.row, moments, this.plan.screens) ?? firstOf(w.row, moments, this.plan.screens, 'bare')!
      const others = moments.filter((m) => m !== at && (m.rows.includes(w.row) || m.bare.includes(w.row))).slice(0, 3)
      for (const m of [...(await this.opened(w, at)), ...others, ...this.beside(w, at)].slice(0, MAX_BESIDE)) {
        if ((await this.drawSet(w, m, true)) !== 'good') continue
        this.drawn.add(w.set.id)
        break
      }
      yield
    }
    for (const w of bare) if (!this.drawn.has(w.set.id)) this.say(w.set, BARE)
  }
  private async opened({ row }: SetWork, at: Moment): Promise<Moment[]> {
    const world = await this.stage(at).catch(late)
    if (!world) return []
    try {
      const v = this.env.variants!
      const own = v.mounted().filter((s) => s.row === row && s.shows).flatMap((s) => s.elements)
      if (!own.length) return v.dialogs().slice(0, MAX_DIALOGS).map((_, dialog) => ({ ...at, dialog }))
      const all = own.flatMap((e) => [...(e.matches('button,[role=button]') ? [e as HTMLElement] : []), ...pressable(e, 3)])
      const specs = all.flatMap((e) => (e.closest('a[href]') ? [] : (specOf(e) ?? []))).slice(0, 3)
      return specs.map((spec) => ({ ...at, pressed: true, did: [...at.did, spec], under: words(at.under, labelFor([spec]) && `After ${labelFor([spec])}`) }))
    } finally {
      world.end()
    }
  }
  private beside(w: SetWork, at: Moment): Moment[] {
    const there = new Set([...at.rows, ...at.bare, ...this.moments.filter((m) => m.start === at.start && !m.did.length).flatMap((m) => [...m.rows, ...m.bare])])
    const picked = this.plan.sets
      .filter((o) => o !== w && there.has(o.row))
      .flatMap((o) => o.set.options.filter((p) => !p.isDefault).map((p) => ({ ...at, picks: { ...at.picks, [o.row]: p.value }, under: words(at.under, `In ${p.label}`) })))
    return [...this.inStates(at), ...picked]
  }
}

// Nothing was pressed or opened on the way there. The options and the states chosen are in the address.
const byAddress = (m: Moment) => !m.did.length && m.dialog < 0
const inState = (look: StateLook) => (look.kind === 'role' ? `Seen as ${look.option}` : `${look.name}: ${look.option}`)
const keyOf = (m: Moment) => JSON.stringify([m.start, m.values, m.did])
const late = (e: unknown) => {
  if (e instanceof Late) throw e
  return null
}
