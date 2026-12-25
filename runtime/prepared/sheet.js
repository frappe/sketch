// The engine's sheet, taken apart so its rules can be put in the order today's page would have them.
//
// Tailwind sorts its rules, and where two are equal (`px-1` and `px-2`, two text colours) the class it met first comes
// first. Today that is the order a visitor met them in: a class of a dialog comes after the classes of the page. So the
// recording says which neighbours are equal, and the stand-in for the engine (tailwind.js) orders those by when each
// class was first seen.

// ------------------------------------------------------------ for the page
// `rules` is a list of [word, css, equal to the one before]: runs of equal ones, as lists of their own.
export function groupsOf(rules) {
  const groups = []
  for (const rule of rules) {
    if (rule[2]) groups.at(-1).push(rule)
    else groups.push([rule])
  }
  return groups
}

export const textOf = (groups) => groups.map((group) => group.map(([, css]) => css).join('\n')).join('\n')

// Puts the rules of the words in `seen` (word → the turn it was first on the page) in the order of their turns. The
// others match nothing on the page, so a group moves only when two seen ones are the wrong way round. True when one did.
export function arrange(groups, seen) {
  let moved = false
  const turn = ([word]) => seen.get(word) ?? Infinity
  for (const group of groups) {
    let last = 0
    let wrong = false
    for (const rule of group) {
      const now = turn(rule)
      if (now === Infinity) continue
      if (now < last) wrong = true
      last = now
    }
    if (!wrong) continue
    group.sort((a, b) => (turn(a) < turn(b) ? -1 : turn(a) > turn(b) ? 1 : 0))
    moved = true
  }
  return moved
}

// Where each word's rules are among their equals: word → [group, place in it] for each rule.
export function placesOf(groups) {
  const places = new Map()
  for (const group of groups)
    group.forEach(([word], place) => places.set(word, [...(places.get(word) ?? []), [group, place]]))
  return places
}

// How many of these turns (lists of words) the engine can meet as one and still make the same order: it puts equal ones
// met together in the order of the recording, so a turn may join when its rules come after those before it. A turn with a
// word of no recording stays alone, because nothing is known about its place.
export function joinable(turns, places, isRecorded) {
  const last = new Map()
  for (const [n, words] of turns.entries()) {
    const found = words.flatMap((word) => places.get(word) ?? [])
    const joins = words.every(isRecorded) && found.every(([group, place]) => place > (last.get(group) ?? -1))
    if (!joins) return Math.max(n, 1)
    for (const [group, place] of found) last.set(group, Math.max(place, last.get(group) ?? -1))
  }
  return turns.length
}

// -------------------------------------------------------- for the build and the recorder
const WRAPPERS = /^@(media|supports|container|layer)\b/

// The sheet as [word, css] pairs, in order. Rules in a row from one word are one pair.
export function rulesIn(sheet, words) {
  const found = []
  const walk = (text, wrap) => {
    for (const [prelude, body] of blocksIn(text)) {
      if (WRAPPERS.test(prelude)) walk(body, (css) => wrap(`${prelude} {${css}}`))
      else found.push([prelude.startsWith('@') ? null : wordOf(prelude, words), wrap(`${prelude} {${body}}`)])
    }
  }
  walk(sheet, (css) => css)
  // A @keyframes names no class. It is made with the rule that follows it.
  for (let i = found.length - 2; i >= 0; i--) found[i][0] ??= found[i + 1][0]
  const pairs = []
  for (const [word, css] of found) {
    if (pairs.length && pairs.at(-1)[0] === word) pairs.at(-1)[1] += `\n${css}`
    else pairs.push([word, css])
  }
  return pairs
}

// `prelude { body }` blocks of a stylesheet, one level deep. Escapes, strings and comments may hold a brace.
const TOKEN = /\\.|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\/\*[\s\S]*?\*\/|[{}]/g
function* blocksIn(text) {
  let depth = 0
  let start = 0
  let open = 0
  for (const { 0: token, index } of text.matchAll(TOKEN)) {
    if (token === '{' && depth++ === 0) open = index
    if (token === '}' && --depth === 0) {
      yield [text.slice(start, open).trim(), text.slice(open + 1, index)]
      start = index + 1
    }
  }
}

// The class a rule was made for. Another one can be in its selector: `.group:hover .group-hover\:flex`, and there the
// one with a variant is it.
function wordOf(selector, words) {
  const ours = classesIn(selector).filter((name) => words.has(name))
  return ours.find((name) => name.includes(':')) ?? ours[0] ?? null
}

// Every class a selector names, without its escapes.
const CLASS = /\.((?:\\[0-9a-f]{1,6} ?|\\.|[\w-]|[^\x00-\x7f])+)/gi
const ESCAPE = /\\(?:([0-9a-f]{1,6}) ?|(.))/gi
export const classesIn = (selector) =>
  [...selector.matchAll(CLASS)].map(([, name]) => name.replace(ESCAPE, (_, hex, char) => (hex ? String.fromCodePoint(parseInt(hex, 16)) : char)))
