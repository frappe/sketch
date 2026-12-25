// Makes the recording of one Prototype: what the compiler and the styles engine answer for its files. It runs in a page
// of its own that never runs the Prototype, so a Prototype cannot change what is recorded for it.
import { compileSFC, compileTS, toCJS } from 'sketch:compiler'
import runtimeWords from './runtime-words.js'
import { hash } from './hash.js'
import { rulesIn } from './sheet.js'
import { wordsIn } from './words.js'

const KEYFRAMES = /@(?:-webkit-)?keyframes\s+["']?([\w-]+)/g
const keyframesIn = (text) => new Set([...text.matchAll(KEYFRAMES)].map((m) => m[1]))

// `max-[600px]:p-2`. Where Tailwind puts one of these, and whether it makes one at all, depends on which others it has
// met, and the recorder shows it every word there is where a page shows it only its own.
const OWN_BREAKPOINT = /(?:^|:)(?:min|max)-\[[^\]]*\]:/

// { recording } or { skipped: why }.
export async function record(files) {
  const sources = Object.values(files)
  const text = sources.join('\n')
  // On a prepared page these two names are the stand-ins, which answer to boot.js and to nobody else.
  if (/sketch:(compiler|tailwind)\b/.test(text)) return { skipped: 'it imports the compiler or the styles engine' }
  const words = wordsIn(sources)
  const breakpoint = words.find((word) => OWN_BREAKPOINT.test(word))
  if (breakpoint) return { skipped: `a breakpoint of its own, ${breakpoint}` }

  const recorded = {}
  for (const [path, source] of Object.entries(files)) {
    if (!/\.(vue|ts|js)$/.test(path)) continue
    const compiled = path.endsWith('.vue') ? await compileSFC(path, source) : compileTS(path, source)
    recorded[path] = { source: hash(source), compiled, module: toCJS(path, compiled.code) }
  }
  const all = [...runtimeWords, ...words]
  const sheet = await sheetFor([all])

  // The sheet holds the @keyframes of every word, on the page or not. One with the Prototype's own name would replace it,
  // wherever the Prototype writes its own: a script can add a stylesheet too.
  const own = keyframesIn(text)
  const shared = [...keyframesIn(sheet)].filter((name) => own.has(name))
  if (shared.length) return { skipped: `@keyframes ${shared.join(', ')}` }

  const known = new Set(runtimeWords)
  return { recording: { files: recorded, words: words.filter((word) => !known.has(word)), rules: await withEquals(sheet, all) } }
}

// What the engine makes of these words when it meets them in turns. A new engine every time, because one remembers the
// order it met them in. Its own page's classes are the only thing it reads, so they go on <body>.
let engines = 0
export async function sheetFor(turns) {
  const { compile } = await import(`${import.meta.resolve('sketch:tailwind')}?engine=${engines++}`)
  for (const words of turns) {
    document.body.className = words.join(' ')
    await compile('recording', true)
  }
  document.body.className = ''
  const sheet = document.getElementById('tw-runtime')
  sheet.remove()
  return sheet.textContent
}

// The sheet's rules, each with whether the engine holds it equal to the one before (sheet.js). The engine does not say,
// so it is asked: the later word of a pair goes first and the earlier one second. If they swap places, they are equal.
async function withEquals(sheet, words) {
  const known = new Set(words)
  const rules = rulesIn(sheet, known)
  let open = rules.slice(1).map((rule, i) => [rules[i], rule])
  while (open.length) {
    // One word can be in several pairs. A pair that asks for the opposite of an earlier one waits for the next round.
    const turn = new Map()
    const asked = new Set()
    for (const pair of open) {
      const [[earlier], [later]] = pair
      if ((turn.get(earlier) ?? 1) !== 1 || (turn.get(later) ?? 0) !== 0 || earlier === later) continue
      turn.set(earlier, 1).set(later, 0)
      asked.add(pair)
    }
    if (!asked.size) break
    const turned = rulesIn(await sheetFor([0, 1].map((n) => words.filter((word) => (turn.get(word) ?? 0) === n))), known)
    const place = new Map(turned.map(([, css], i) => [css, i]))
    for (const [earlier, later] of asked) if (place.get(later[1]) < place.get(earlier[1])) later[2] = 1
    open = open.filter((pair) => !asked.has(pair))
  }
  return rules
}
