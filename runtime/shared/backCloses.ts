// On a phone the browser's Back (its button, or a swipe from the edge of the screen) closes the sheet that is open, one
// page of it at a time, and stays on the page.
//
// Everything open has a history entry of its own, on the address it opened on, with its id in the entry's state. Back takes
// the entry away, and what it stood for closes. What closes another way has its entry taken away for it, so Back never
// has a dead one to go through. A dialog that stays open (it is sending) gets its entry back.
//
// This is frappe-ui's `useDismissOnBack`, made smaller, for a frappe-ui that does not have it yet. Once Sketch runs one
// that does, its BottomSheet does all of this and this file can go.
import { onBeforeUnmount, watch } from 'vue'

interface Layer {
  id: string
  dismiss: () => void
}

/** Ids stay apart across reloads: the browser keeps the entries of the page before the reload. */
const LOAD = Date.now().toString(36)
/** Our own `history.go` says nothing when something else took its place. */
const LOST_MS = 1000

/** What is open, the last to open last. */
const layers: Layer[] = []
let count = 0
/** A look for entries left behind is on its way. */
let tidying = false
/** Our own `history.go` is on its way. */
let returning = 0
/** The router is on its way to another page. */
let navigating = 0
/** The browser is on its way to another page: a `history.go` now would call it off. */
let leaving = false
let waiting: (() => void)[] = []
/** Where the page is now, when its address changed with a sheet open (`replaceAddress`). A reload finds it in the state. */
let moved: string | null = history.state?.sheetsMoved ? location.href : null

/** The ids on the entry the browser is at, first opened first. One entry was added for each. */
const ids = (): string[] => history.state?.sheets ?? []
const isOpen = (id: string) => layers.some((layer) => layer.id === id)
const setIds = (sheets: string[]) => history.replaceState({ ...history.state, sheets }, '')
/** The rest of the state is the router's, and stays. */
const push = (sheets: string[]) => history.pushState({ ...history.state, sheets, sheetsOn: location.href }, '')

/** What opens as something else closes takes over its entry. */
function addEntry({ id }: Layer): void {
  const on = ids()
  const last = on.at(-1)
  if (last && !isOpen(last)) setIds([...on.slice(0, -1), id])
  else push([...on, id])
}

function opened(layer: Layer): void {
  leaving = false
  layers.push(layer)
  if (!returning) addEntry(layer)
}

function closed(layer: Layer): void {
  const at = layers.indexOf(layer)
  if (at < 0) return
  layers.splice(at, 1)
  tidySoon()
}

/** After whatever the press that closed it does next. */
function tidySoon(): void {
  if (tidying) return
  tidying = true
  setTimeout(tidy)
}

/** Goes back over the entries of what has closed. */
function tidy(): void {
  tidying = false
  if (returning || navigating || leaving) return
  const on = ids()
  let dead = 0
  while (dead < on.length && !isOpen(on[on.length - 1 - dead])) dead++
  // The router put another page on this entry: that one stays.
  if (dead && history.state.sheetsOn !== location.href) setIds(on.slice(0, -dead))
  else if (dead) {
    returning = window.setTimeout(returned, LOST_MS)
    return history.go(-dead)
  }
  waiting.forEach((resolve) => resolve())
  waiting = []
}

function returned(): void {
  clearTimeout(returning)
  returning = 0
  for (const layer of layers) if (!ids().includes(layer.id)) addEntry(layer)
  tidySoon()
}

window.addEventListener('popstate', () => {
  if (moved) replaceAddress(moved)
  if (returning) return returned()
  const on = ids()
  const left = layers.filter((layer) => !on.includes(layer.id))
  for (const layer of [...left].reverse()) layer.dismiss()
  setTimeout(() => {
    const kept = left.filter((layer) => isOpen(layer.id)).map((layer) => layer.id)
    if (kept.length) putBack(kept, on)
    tidySoon()
  })
})

/** What Back did not close. A question that it opened instead stays on top of it. */
function putBack(kept: string[], on: string[]): void {
  const now = ids()
  const below = [...now.filter((id) => on.includes(id)), ...kept]
  const asking = now.filter((id) => !on.includes(id))
  if (asking.length) setIds(below)
  push([...below, ...asking])
}

window.addEventListener('beforeunload', () => (leaving = true))
window.addEventListener('pageshow', () => (leaving = false))
// Reloaded with a sheet open: its entry is still there, and no sheet.
if (ids().length) window.addEventListener('load', tidySoon)

/** While `open`, Back calls `dismiss` and stays on the page. Call it in `setup`. */
export function useBackCloses(open: () => boolean, dismiss: () => void): void {
  const layer = { id: `${LOAD}-${++count}`, dismiss }
  watch(open, (now) => (now ? opened(layer) : closed(layer)), { immediate: true })
  onBeforeUnmount(() => closed(layer))
}

/** Once what just closed has left the history: for what changes the page or its address right after. */
export async function backSettled(): Promise<void> {
  if (!layers.length && !ids().length) return
  // What closes has said so by then.
  await new Promise((resolve) => setTimeout(resolve))
  if (tidying || returning || navigating) await new Promise<void>((resolve) => waiting.push(resolve))
}

/**
 * `history.replaceState`, for a page that writes something new in its address while a sheet may be open. The browser is at
 * the sheet's entry then, and the one under it still has the old address: it gets the new one as soon as the browser is
 * back on it, so nobody sees or copies the old one. Everything in the Viewer that writes its address goes through here: a
 * plain `replaceState` under a sheet would leave an older address to come back.
 */
export function replaceAddress(url: string | URL): void {
  const onSheet = ids().length > 0 && history.state.sheetsOn === location.href
  const sheetsOn = new URL(url, location.href).href
  history.replaceState(onSheet ? { ...history.state, sheetsOn, sheetsMoved: true } : history.state, '', url)
  moved = onSheet ? sheetsOn : null
}

interface Router {
  push: (to: any) => Promise<any>
  replace: (to: any) => Promise<any>
}

/** A link pressed in a sheet still goes where it goes: nothing is tidied until the router is there. */
export function followRouter(router: Router): void {
  const { push, replace } = router
  const followed = (go: Promise<any>) => {
    navigating++
    return go.finally(() => --navigating || tidySoon())
  }
  router.push = (to) => followed(push(to))
  router.replace = (to) => followed(replace(to))
}
