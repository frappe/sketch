// A world is one run of the prototype from its first state: its own modules, app and router, in this document. A flow
// starts in a new one, so nothing done in another flow shows in it. Compiling happens once, for all of them.
//
// The recorder plays faster than a person waits. A prototype fakes loading with timers, so a short timer its own code
// sets runs at a tenth of its time (`quick`), and `settled` waits for the ones still pending. Timers a library sets are
// left alone: the toast that hides after five seconds still does.
import { nextTick, type App } from 'vue'
import type { Router } from 'vue-router'
import type { recorder } from '../variants/recorder'
import type { Do } from './types'

export type Env = {
  // A fresh app and router, not mounted yet, at the address already in the URL.
  fresh: () => { app: App; router: Router; error: () => string }
  files: Record<string, string>
  // Every relative import a file makes, resolved.
  imports: Record<string, string[]>
  title: string
  // The flows written in src/flows, loaded: [file, what it exports].
  flows: () => [file: string, exported: unknown, broken?: string][]
  forget: () => void
  // Takes away the toasts on show.
  quiet: () => void
  // The sets and demo states of the prototype; null for one that has none.
  variants: typeof recorder | null
  // The world on show, and what is done each time a still of it is taken (moments.ts).
  world?: World | null
  saw?: (world: World) => void
  // The theme the page is in, as frappe-ui holds it, and a way to change it.
  scheme: () => string
  paint: (theme: string) => void
  // Whether the prototype's script reads the theme; null for one that holds a theme of its own.
  themed?: boolean | null
  // How to get past a first screen that stands before all others (gate.ts), done in every new world.
  pass?: Pass | null
  // Builds the classes on the page that have no style yet.
  styles: () => Promise<unknown>
}
// Seen as another person, or by going through the first screens as a new one does.
export type Pass = { state: [string, string] } | { start: string; enter: (world: World) => Promise<void>; did: Do[] }
// `start` and `did`: the address it was opened at and what was done since, which leads to the same page in another world.
export type World = { start: string; did: Do[]; router: Router; route: () => any; path: () => string; error: () => string; end: () => void }

const QUICK = 3000
const SPEED = 0.1
const own = () => /\bsrc\/[^\s:)]+\.(vue|ts|js)/.test(new Error().stack ?? '')

type Pending = { timers: Set<number>; loops: Set<number>; fetching: number; listeners: [EventTarget, string, any, any][] }
let now: Pending | null = null
export const external: string[] = []

const real = {
  setTimeout: window.setTimeout.bind(window),
  clearTimeout: window.clearTimeout.bind(window),
  setInterval: window.setInterval.bind(window),
  clearInterval: window.clearInterval.bind(window),
  fetch: window.fetch?.bind(window),
  listen: EventTarget.prototype.addEventListener,
}
export const sleep = (ms: number) => new Promise<void>((r) => real.setTimeout(r, ms))
export const frames = async (n = 1) => {
  for (let i = 0; i < n; i++) await new Promise<void>((r) => requestAnimationFrame(() => r()))
}

// The fonts a prototype adds by script: they are in no style sheet, so their rules are written down here for the stills.
export const scriptFonts = new Set<string>()
const FONT_MAX = 1_500_000
const asUrl = (b: BufferSource) => {
  const bytes = new Uint8Array(b instanceof ArrayBuffer ? b : b.buffer)
  if (bytes.length > FONT_MAX) return ''
  let text = ''
  for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192))
  return `url("data:font/woff2;base64,${btoa(text)}")`
}

// Once, before the first world: the page's own way out is shut, and what a world sets off is counted.
export function prepare() {
  window.setTimeout = ((fn: any, ms = 0, ...args: any[]) => {
    const w = now
    if (!w || typeof fn !== 'function' || !own()) return real.setTimeout(fn, ms, ...args)
    const quick = ms <= QUICK
    const id: number = real.setTimeout(
      () => {
        w.timers.delete(id)
        fn(...args)
      },
      quick ? ms * SPEED : ms,
    )
    if (quick) w.timers.add(id)
    else w.loops.add(id)
    return id
  }) as any
  window.clearTimeout = ((id: number) => {
    now?.timers.delete(id)
    real.clearTimeout(id)
  }) as any
  window.setInterval = ((fn: any, ms = 0, ...args: any[]) => {
    const w = now
    const mine = !!w && own()
    const id = real.setInterval(fn, mine && ms < 1000 ? ms * SPEED : ms, ...args)
    if (mine) w!.loops.add(id)
    return id
  }) as any
  if (real.fetch)
    window.fetch = (...a: Parameters<typeof fetch>) => {
      const w = now
      if (w) w.fetching++
      return real.fetch(...a).finally(() => w && w.fetching--)
    }
  EventTarget.prototype.addEventListener = function (this: EventTarget, type: string, fn: any, o?: any) {
    if (now && fn && (this === window || this === document || this === document.body || this === document.documentElement) && own()) now.listeners.push([this, type, fn, o])
    return real.listen.call(this, type, fn, o)
  }

  const Face = window.FontFace
  window.FontFace = class extends Face {
    constructor(family: string, source: string | BufferSource, d: FontFaceDescriptors = {}) {
      super(family, source, d)
      const src = typeof source === 'string' ? source : asUrl(source)
      if (!src) return
      const more = [['weight', d.weight], ['style', d.style], ['stretch', d.stretch]].flatMap(([k, v]) => (v ? [`font-${k}:${v};`] : []))
      if (d.unicodeRange) more.push(`unicode-range:${d.unicodeRange};`)
      scriptFonts.add(`@font-face{font-family:${JSON.stringify(family.replace(/^['"]|['"]$/g, ''))};src:${src};${more.join('')}}`)
    }
  }

  window.open = ((url?: string | URL) => (external.push(String(url ?? '')), null)) as any
  window.alert = () => {}
  window.confirm = () => true
  window.prompt = (_m, d) => d || 'Sample'
  window.print = () => {}
  try {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async () => {}, write: async () => {}, readText: async () => '', read: async () => [] } })
  } catch {}
  // A link to another site, and a form nobody handles, would take this page away.
  window.addEventListener('click', (e) => {
    const a = (e.target as Element | null)?.closest?.('a[href]') as HTMLAnchorElement | null
    if (!a || e.defaultPrevented) return
    const href = a.getAttribute('href') ?? ''
    if (href.startsWith('#') && a.target !== '_blank') return
    e.preventDefault()
    if (!href.startsWith('#')) external.push(href)
  })
  window.addEventListener('submit', (e) => e.defaultPrevented || e.preventDefault())

  // Everything arrives at once: a dialog is open or closed, never on its way.
  const still = document.createElement('style')
  still.id = 'record-still'
  still.textContent =
    '*,*::before,*::after{animation-duration:1ms!important;animation-delay:0s!important;animation-iteration-count:1!important;transition-duration:0s!important;transition-delay:0s!important;scroll-behavior:auto!important;caret-color:transparent!important}'
  document.head.append(still)
}

const attrs = (el: Element) => [...el.attributes].map((a) => [a.name, a.value] as const)
function putBack(el: Element, was: (readonly [string, string])[]) {
  for (const a of [...el.attributes]) if (!was.some(([n]) => n === a.name)) el.removeAttribute(a.name)
  for (const [n, v] of was) if (el.getAttribute(n) !== v) el.setAttribute(n, v)
}

let base: { html: (readonly [string, string])[]; body: (readonly [string, string])[]; kids: Set<Element> } | null = null

// `before` is called on the empty page, to choose what is drawn on it.
export async function open(env: Env, path: string, before?: () => void): Promise<World> {
  base ??= { html: attrs(document.documentElement), body: attrs(document.body), kids: new Set(document.body.children) }
  const from = base
  now = { timers: new Set(), loops: new Set(), fetching: 0, listeners: [] }
  const mine = now
  localStorage.clear()
  sessionStorage.clear()
  env.forget()
  // One flow may have switched the theme.
  if (env.scheme() !== 'system') env.paint('system')
  const pass = env.pass
  if (pass && 'state' in pass) env.variants?.set(...pass.state)
  before?.()
  history.replaceState(null, '', '#' + (pass && 'enter' in pass ? pass.start : path))
  const { app, router, error } = env.fresh()
  const end = () => {
    try {
      app.unmount()
    } catch {}
    ;(router as any).options.history.destroy?.()
    for (const id of mine.timers) real.clearTimeout(id)
    for (const id of mine.loops) (real.clearTimeout(id), real.clearInterval(id))
    for (const [t, type, fn, o] of mine.listeners) t.removeEventListener(type, fn, o)
    document.getElementById('app')!.replaceChildren()
    for (const el of [...document.body.children]) if (!from.kids.has(el)) el.remove()
    putBack(document.documentElement, from.html)
    putBack(document.body, from.body)
    window.scrollTo(0, 0)
    if (now === mine) now = null
    if (env.world === world) env.world = null
  }
  const world: World = { start: path, did: [], router, error, end, route: () => router.currentRoute.value, path: () => router.currentRoute.value.fullPath }
  env.world = world
  try {
    await Promise.race([router.isReady(), sleep(4000)])
    app.mount('#app')
    await settled(env)
    if (pass && 'enter' in pass) {
      await pass.enter(world)
      env.quiet()
      await router.push(path)
      await settled(env)
      world.did = []
    }
  } catch (e) {
    end()
    throw e
  }
  return world
}

// Waited for once, and not on every page after that.
const slow = new Set<string>()
const PICTURES = 1500

const BUSY = '[aria-busy="true"], .fui-skeleton'
// The page has stopped changing: its short timers and fetches are done, nothing says it is loading, and a frame passed
// without a change. Never longer than `cap`: a page that ticks for ever is taken as it is.
export async function settled(env: Env, cap = 1500) {
  await nextTick()
  const end = performance.now() + cap
  let changed = false
  const seen = new MutationObserver(() => (changed = true))
  seen.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true })
  try {
    // Three still frames in a row: a transition of Vue's puts its first look on the page, and takes it off two frames later.
    for (let still = 0; still < 3 && performance.now() < end; ) {
      changed = false
      await frames(1)
      still = changed || now?.timers.size || now?.fetching || document.querySelector(BUSY) ? 0 : still + 1
    }
  } finally {
    seen.disconnect()
  }
  await env.styles()
  const pictures = [...document.images].filter((i) => !i.complete && !slow.has(i.src))
  if (!pictures.length) return
  await Promise.race([Promise.all(pictures.map((i) => new Promise((r) => (i.onload = i.onerror = r)))), sleep(PICTURES)])
  for (const i of pictures) if (!i.complete) slow.add(i.src)
  // What is shown in the place of one that failed.
  await frames(1)
}
