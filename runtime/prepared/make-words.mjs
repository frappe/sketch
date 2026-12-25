// Writes runtime-words.js: the words in the Runtime's own files that can be on a page as a class. Every recording's rules
// are made for these too, so a component that opens later finds its styles. One list per Runtime, made by build.sh.
// usage: node make-words.mjs <built Runtime> > runtime-words.js (build.sh bundles it first: it imports TypeScript)
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import postcss from 'postcss'
import { CANDIDATES, classOf } from '../shared/tweak.ts'
import { classesIn } from './sheet.js'
import { wordsIn } from './words.js'

const runtime = path.resolve(process.argv[2])

// These two are what the stand-ins replace. Their words are never on a page.
const NOT_DRAWN = new Set(['compiler.js', 'tailwind.js'])
// Minified code is full of words like `o[2],`. A plain name stays (`group`, `cm-editor`, and `h-6.5`, which frappe-ui
// writes and Tailwind has no rule for); anything else has to be one the engine makes a rule for.
const NAME = /^[a-z][a-z0-9]*([-_]+[a-zA-Z0-9]+)*(-\d+\.5)?$|^(group|peer)\/[\w-]+$/
// The classes the owner's Tweak offers. The frame's agent puts them together from parts, so no scan sees them, tries
// them all on at once, and drops every one that has no rule within a quarter of a second (runtime/agent/tweakDom.ts).
const TWEAKS = Object.entries(CANDIDATES).flatMap(([group, keys]) => keys.map((key) => classOf(group, key)))

// The built engine itself, on a page that is only what it reads: elements with classes, and a <style> to write to.
async function withRule(words) {
  const sheet = { isConnected: true, textContent: '' }
  globalThis.document = { querySelectorAll: () => [{ classList: words }], createElement: () => sheet, head: { append() {} } }
  const { compile } = await import(pathToFileURL(path.join(runtime, 'tailwind.js')).href)
  await compile('words', true)
  const named = new Set()
  postcss.parse(sheet.textContent).walkRules((rule) => classesIn(rule.selector).forEach((name) => named.add(name)))
  return named
}

const drawn = fs.readdirSync(runtime).filter((file) => file.endsWith('.js') && !NOT_DRAWN.has(file))
const sources = drawn.map((file) => fs.readFileSync(path.join(runtime, file), 'utf8'))
const all = [...new Set([...wordsIn(sources), ...TWEAKS])].sort()
const ruled = await withRule(all)
const words = all.filter((word) => ruled.has(word) || NAME.test(word))
process.stdout.write(`export default ${JSON.stringify(words.join(' '))}.split(' ')\n`)
