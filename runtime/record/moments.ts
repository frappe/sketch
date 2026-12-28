// Where each set of options and each demo state was on the page. Every still that is taken notes what is mounted, so a
// set behind a click, or a state of a dialog, is looked up and not searched for: the moment that had it is played again
// with another option chosen (views.ts).
import type { Declared, Mounted } from '../variants/recorder'
import { labelFor, layer } from './act'
import { titleOf } from './explore'
import type { Site } from './sitemap'
import type { Do, OptionSet, StateLook } from './types'
import type { Env, World } from './worlds'

// One place in the prototype, and all it takes to be there: an address, what is done on it, the options (by a set's row)
// and demo values (by a state's id) chosen before, and which of its closed dialogs is held open. `under` says it in words.
export type Moment = {
  screen: string
  start: string
  did: Do[]
  picks: Record<string, string>
  values: Record<string, string>
  dialog: number
  under: string
  rows: string[]
  // Sets that are there and show nothing: an option may be to leave the thing out, or it is for a phone.
  bare: string[]
  // The last thing done was to press the set itself: what that opened is part of it.
  pressed?: boolean
  states: string[]
}
export type Known = Pick<Mounted, 'key' | 'path' | 'name' | 'file' | 'page' | 'options'>
export type Chosen = Partial<Pick<Moment, 'picks' | 'values' | 'dialog' | 'under'>>

const FEW = 3
export const isPlain = (m: Moment) => !m.did.length && m.dialog < 0 && !Object.keys(m.picks).length && !Object.keys(m.values).length
export const words = (...parts: string[]) => [...new Set(parts.flatMap((p) => p.split(' · ')).filter(Boolean))].join(' · ')

export class Moments {
  list: (Omit<Moment, 'screen'> & { route: any })[] = []
  sets: Record<string, Known> = {}
  states: Record<string, Declared> = {}
  // How many moments had each set: a few, as it may only be there in part in the first.
  private showed = new Map<string, number>()
  constructor(
    private env: Env,
    before: Moment[] = [],
  ) {
    for (const m of before) this.count(m.rows)
  }

  private count = (rows: string[]) => rows.forEach((row) => this.showed.set(row, (this.showed.get(row) ?? 0) + 1))

  // A page as it opens notes all it has; any other place only what few moments had before it.
  note = (world: World, chosen: Chosen = {}) => {
    const v = this.env.variants
    if (!v) return
    const plain = !world.did.length && !chosen.picks
    const mounted = v.mounted()
    const states = v.states()
    const rows = [...new Set(mounted.filter((s) => s.shows).map((s) => s.row))].filter((row) => plain || (this.showed.get(row) ?? 0) < FEW)
    const bare = [...new Set(mounted.map((s) => s.row))].filter((row) => !rows.includes(row) && !this.sets[row])
    const ids = states.map((s) => s.id).filter((id) => plain || !this.states[id])
    for (const { row, key, path, name, file, page, options } of mounted) this.sets[row] ??= { key, path, name, file, page, options }
    for (const s of states) this.states[s.id] ??= s
    this.count(rows)
    if (!rows.length && !bare.length && !ids.length) return
    const did = [...world.did]
    this.list.push({ route: world.route(), start: world.start, did, picks: {}, values: {}, dialog: -1, under: after(did), rows, bare, states: ids, ...chosen, ...(chosen.under === undefined ? {} : { under: words(chosen.under, after(did)) }) })
  }
  at = (site: Pick<Site, 'at'>): Moment[] => this.list.map(({ route, ...m }) => ({ screen: site.at(route), ...m }))
}

function after(did: Do[]) {
  if (!did.length) return ''
  const open = layer()
  const title = open && titleOf(open)
  if (title) return `In ${title}`
  const label = labelFor(did)
  return label && label !== 'Fill in' ? `After ${label}` : ''
}

// ---- All there is, before any of it is drawn
export type SetWork = { row: string; set: OptionSet }
// `live`: it takes a change on the page as it is.
export type LookWork = { id: string; moment: Moment; look: StateLook; live?: boolean }
export const NO_TIME = 'There was no time left to draw it.'

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
const free = (want: string, taken: Set<string>) => {
  let name = want
  for (let n = 2; taken.has(name); n++) name = `${want}-${n}`
  taken.add(name)
  return name
}
// The same for a file from one recording to the next, whatever other sets there are.
const mark = (s: string) => {
  let h = 5381
  for (let i = 0; i < s.length; i++) h = (Math.imul(h, 33) ^ s.charCodeAt(i)) >>> 0
  return h.toString(36).slice(-4).padStart(4, '0')
}

// The address of a page on an option or a state, or on none of that key, as the Runtime writes it (variants/state.ts mirrorParam).
export function linkTo(path: string, param: 'v' | 's', key: string, option = '') {
  const [at, query = ''] = path.split('?')
  const all = new URLSearchParams(query)
  all.set(param, [...(all.get(param)?.split(',') ?? []).filter((p) => p && !p.startsWith(`${key}.`)), ...(option ? [`${key}.${option}`] : [])].join(','))
  if (!all.get(param)) all.delete(param)
  return `${at}${all.size ? '?' : ''}${all.toString().replace(/%2F/gi, '/').replace(/%2C/gi, ',').replace(/%40/g, '@')}`
}

export function setsOf(env: Env, moments: Moment[], known: Record<string, Known>, order: { id: string; path: string }[], files: Record<string, string>): SetWork[] {
  const v = env.variants
  if (!v) return []
  const all = v.all().flatMap((s) => {
    if (s.name !== null) return [{ ...s, name: s.name }]
    // A tag bound to a name only a render knows is the sets its file drew beside those it names.
    const own = new Set(v.all().filter((o) => o.file === s.file).map((o) => o.row))
    const drawn = Object.entries(known).filter(([row, k]) => k.file === s.file && !own.has(row))
    return drawn.length ? drawn.map(([row, k]) => ({ row, name: k.name, file: k.file, options: k.options })) : [{ ...s, name: s.file.split('/').pop()!.replace(/\.vue$/, '') }]
  })
  const taken = new Set<string>()
  const out = all.map(({ row, name, file, options }): SetWork => {
    const id = free(`${slug(name).slice(0, 60) || 'set'}-${mark(file)}`, taken)
    const at = known[row]
    const key = at?.key ?? (slug(name) || 'set')
    const screen = firstOf(row, moments, order)?.screen || order.find((s) => files[s.id] && v.reaches(files[s.id], file))?.id || ''
    const path = order.find((s) => s.id === screen)?.path ?? '/'
    const names = new Set<string>()
    const set: OptionSet = {
      id: `var:${id}`,
      key,
      name,
      file,
      page: at?.path ?? '',
      screen,
      under: '',
      part: null,
      options: (at?.options ?? options).map((o) => ({
        value: o.value,
        label: o.label,
        author: o.author ?? '',
        isDefault: !!o.isDefault,
        from: o.from ?? '',
        pic: `var:${id}:${free(slug(o.value).slice(0, 80) || 'option', names)}`,
        path: o.isDefault ? path : linkTo(path, 'v', key, o.value),
      })),
    }
    return { row, set }
  })
  const place = (w: SetWork) => (order.findIndex((s) => s.id === w.set.screen) + 1 || 1e6) - 1
  return out.sort((a, b) => place(a) - place(b))
}

// The first of the main screens that has it as it opens, else the moment it takes least to be at.
export function firstOf(row: string, moments: Moment[], order: { id: string }[], has: 'rows' | 'bare' = 'rows') {
  const place = (m: Moment) => (order.findIndex((s) => s.id === m.screen) + 1 || 1e6) - 1
  return moments.filter((m) => m[has].includes(row)).sort((a, b) => cost(a) - cost(b) || a.did.length - b.did.length || place(a) - place(b))[0]
}
const cost = (m: Moment) => (isPlain(m) ? 0 : m.dialog >= 0 ? 2 : 1) + 3 * Object.keys(m.picks).length + 3 * Object.keys(m.values).length

// The states a moment has that are not listed yet. A page's own are listed on each of its screens, one of the whole app
// once, on the first page there is, and one of an option with its set.
export function looksOf(m: Moment, states: Record<string, Declared>, sets: SetWork[], listed: LookWork[]): LookWork[] {
  const out: LookWork[] = []
  if (!m.screen) return out
  for (const id of m.states) {
    const s = states[id]
    const app = !s.path && !s.of
    const owner = s.of ? ownerOf(s.of, sets) : null
    if ((s.of && !owner) || (app && listed.some((o) => o.id === id))) continue
    const names = new Set([slug(s.value)])
    for (const option of s.options) if (option !== s.value) {
      const name = free(slug(option).slice(0, 80) || 'option', names)
      const look = lookAt(m, s, app, option, `st:${owner ? owner.pic.slice(4) : m.screen}:${stateKey(s)}:${name}`)
      if (![...listed, ...out].some((o) => o.look.pic === look.look.pic)) out.push(owner ? { ...look, look: { ...look.look, set: owner.set, of: owner.of } } : look)
    }
  }
  return out
}
export const lookAt = (moment: Moment, s: Declared, app: boolean, option: string, pic: string): LookWork => ({
  id: s.id,
  moment,
  look: { screen: moment.screen, kind: s.kind, name: s.name, key: s.key, option, app, pic, path: s.of ? moment.start : linkTo(moment.start, 's', s.key, slug(option)) },
})
const stateKey = (s: Declared) => slug(s.key.split('@')[0]).slice(0, 60) || 'state'

function ownerOf(of: string, sets: SetWork[]) {
  for (const { set } of sets) for (const o of set.options) if (slug(`${set.name}/${o.label}`) === slug(of)) return { set: set.id, of: o.value, pic: o.pic }
  return null
}
