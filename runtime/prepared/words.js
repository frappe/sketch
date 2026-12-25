// Every word in a source text that could be a class name. The recorder compiles these, so a class missing here makes a
// visitor download the styles engine, and a word too many costs a few bytes. So it takes too much on purpose: prose,
// property names and code go in, and the engine ignores what is not a class.
//
// Tailwind's own scanner is not used: the engine is bundled with its scanner switched off (runtime/tailwind/entry.js).

// Between classes in markup, in strings and in the code the compiler writes.
const PLAIN = /[^\s"'`<>={}(),;]+/g
// A bracket holds what would otherwise end a word, other brackets included: `before:content-['']`,
// `grid-cols-[repeat(2,1fr)]`, `[&_[data-slot=label]>*]:hidden`. Two levels inside the first are more than Tailwind reads.
const INNER = String.raw`\[[^\s[\]]*\]`
const MIDDLE = String.raw`\[(?:[^\s[\]]|${INNER})*\]`
const OUTER = String.raw`\[(?:[^\s[\]]|${MIDDLE})*\]`
const BRACKETS = new RegExp(String.raw`(?:[^\s"'\`<>={}(),;[\]]|${OUTER})+`, 'g')
// The key of `:class="{ hidden: !open }"`.
const KEY = /(?<![\w-])([\w-]+):/g
// A class a stylesheet names: `.deal-card:hover`.
const SELECTOR = /\.(-?[a-zA-Z_][\w-]*)/g

// How a class can start. An upper case first letter is never one of Tailwind's.
const STARTS = /^[!@*[\-a-z0-9]/
const LONGEST = 200

export function wordsIn(sources) {
  const words = new Set()
  const add = (word) => word.length <= LONGEST && STARTS.test(word) && words.add(word)
  for (const source of sources) {
    // Inside a string, `\n` is a space and `\'` is a quote.
    const text = source.replace(/\\[nrt]/g, ' ').replace(/\\(["'`])/g, '$1')
    for (const [word] of text.matchAll(PLAIN)) add(word)
    for (const [word] of text.matchAll(BRACKETS)) add(word)
    for (const [, word] of text.matchAll(KEY)) add(word)
    for (const [, word] of text.matchAll(SELECTOR)) add(word)
  }
  return [...words].sort()
}
