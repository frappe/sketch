// Stands in for the styles engine (runtime/tailwind/entry.js) on a page that came with a recording. It adds the
// recorded rules, keeps them in the order today's page would have them, and watches for a class they were not made for.
// The first one brings in the real engine.
import { recording } from './recording.js'
import runtimeWords from './runtime-words.js'
import { arrange, groupsOf, joinable, placesOf, textOf } from './sheet.js'

const real = recording ? null : await import('sketch:real-tailwind')

// boot.js reports these. On a recorded page they stay empty until the real engine is needed, and then say for which class.
export const stats = real ? real.stats : []

// The words the rules were compiled from. A class outside this list may need a rule nobody made.
const covered = recording && new Set([...runtimeWords, ...recording.words])

// Never one of Tailwind's: a plain name with an upper case letter, and the names Vue gives a transition while it runs.
const NEVER = /^[\w-]*[A-Z][\w-]*$|-(enter|leave)-(from|active|to)$/
const isCovered = (name) => covered.has(name) || NEVER.test(name)

// Every class that was on the page, by the turn it came in: the first screen, then each change that brought a new one.
const turns = []
const seen = new Map()

// Notes the new classes on the page as a turn. False when there are none.
function look() {
  const words = []
  for (const el of document.querySelectorAll('[class]'))
    for (const name of el.classList) {
      if (seen.has(name)) continue
      seen.set(name, turns.length)
      words.push(name)
    }
  if (words.length) turns.push(words)
  return words.length > 0
}

// The canvas map's recorder asks the engine for these two (feat/canvas-map). It never runs on a prepared page, but boot.js
// names them, so that branch and this one can land in any order.
export const seed = (sources) => real?.seed(sources)
export const idle = () => real?.idle()

// boot.js calls this after the mount. The sheet goes in now and not earlier: today a component that measures itself on
// mount does so without these styles, and it has to read the same size here.
export function start() {
  if (real) return real.start()
  const groups = groupsOf(recording.rules)
  const sheet = document.createElement('style')
  sheet.id = 'tw-runtime'
  sheet.textContent = textOf(groups)
  document.head.append(sheet)
  let engine
  const update = () => {
    if (!look()) return engine
    // A Prototype can remove every <style>. The engine puts its sheet back at the next new class.
    if (!sheet.isConnected) document.head.append(sheet)
    if (arrange(groups, seen)) sheet.textContent = textOf(groups)
    const missing = turns.at(-1).find((name) => !isCovered(name))
    if (missing) engine ??= takeOver(sheet, missing, observer)
    return engine
  }
  const observer = new MutationObserver(update)
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['class'],
    childList: true,
    subtree: true,
  })
  return update()
}

// The real engine has to meet the classes in the turns they came in, or two equal ones could swap and change what is
// already on the page. So it is shown one turn after another, with its sheet switched off, and then takes over. The
// observer goes on meanwhile: a dialog can open and close in that time, and its classes are a turn of their own.
async function takeOver(sheet, name, observer) {
  stats.push({ reason: 'not recorded', name })
  const engine = await import('sketch:real-tailwind')
  const places = placesOf(groupsOf(recording.rules))
  let own
  for (let next = 0; next < turns.length; ) {
    const count = joinable(turns.slice(next), places, isCovered)
    await showing(turns.slice(next, next + count).flat(), () => engine.compile('recorded', true))
    next += count
    own ??= [...document.querySelectorAll('#tw-runtime')].find((el) => el !== sheet)
    own.media = 'not all'
    // Each takes tens of milliseconds. The page draws and answers in between.
    await new Promise((done) => setTimeout(done))
  }
  observer.disconnect()
  await engine.start()
  own.removeAttribute('media')
  // In this one's place, so what was added after it still wins.
  sheet.replaceWith(own)
}

// Calls `compile` with these words as the only classes on the page. It reads the page first thing, before it waits for
// anything, so nobody else can find the page like this.
function showing(words, compile) {
  document.querySelectorAll = () => [{ classList: words }]
  try {
    return compile()
  } finally {
    delete document.querySelectorAll
  }
}
