// Stands in for the styles engine (runtime/tailwind/entry.js) on a page that came with a recording. It adds the
// recorded rules, keeps them in the order today's page would have them, and watches for a class they were not made for.
// The first one brings in the real engine.
import { recording } from './recording.js'
import runtimeWords from './runtime-words.js'
import { arrange, groupsOf, textOf } from './sheet.js'

const real = recording ? null : await import('sketch:real-tailwind')

// boot.js reports these. On a recorded page they stay empty until the real engine is needed, and then say for which class.
export const stats = real ? real.stats : []

// The words the rules were compiled from. A class outside this list may need a rule nobody made.
const covered = recording && new Set([...runtimeWords, ...recording.words])

// Never one of Tailwind's: a plain name with an upper case letter, and the names Vue gives a transition while it runs.
const NEVER = /^[\w-]*[A-Z][\w-]*$|-(enter|leave)-(from|active|to)$/

// Every class that was on the page, and the turn it came in: 0 for the first screen, then one for every change.
const seen = new Map()
let turn = 0

// Notes the classes on the page. Returns one that is not covered, if there is one.
function look() {
  let missing = null
  for (const el of document.querySelectorAll('[class]'))
    for (const name of el.classList) {
      if (seen.has(name)) continue
      seen.set(name, turn)
      if (!covered.has(name) && !NEVER.test(name)) missing ??= name
    }
  turn++
  return missing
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
    const met = seen.size
    const missing = look()
    if (seen.size > met && arrange(groups, seen)) sheet.textContent = textOf(groups)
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

// The real engine reads its classes off the page. So the ones that were here and left are put on an element that is gone
// again before anything draws: the engine has to know they came before the new one. The observer goes on while the engine
// is on its way, because a dialog can open and close in that time.
async function takeOver(sheet, name, observer) {
  stats.push({ reason: 'not recorded', name })
  const engine = await import('sketch:real-tailwind')
  observer.disconnect()
  look()
  const past = document.createElement('meta')
  past.className = [...seen.keys()].join(' ')
  document.head.append(past)
  const compiled = engine.start()
  past.remove()
  await compiled
  // The engine appends its own sheet. It takes this one's place, so what was added after it still wins.
  sheet.replaceWith(document.querySelector('#tw-runtime ~ #tw-runtime'))
}
