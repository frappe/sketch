// What the assistant's parts share: the shape of an answer, its small text format, and timers that stop with the part.
import { onScopeDispose } from 'vue'

/** Something the answer used: a page, a report, a record. */
export type Source = { name: string; title: string; icon?: string; company?: string; to?: string }
export type Step = { label: string; done?: string; icon?: string; sources?: Source[] }
export type Reply = { text: string; steps?: Step[]; seconds?: number; sources?: Source[]; related?: string[]; [key: string]: any }
export type Mine = { me: string; files?: string[] }

type Word = { text: string; bold?: boolean; cites?: number[] }
export type Block = { kind: 'p' | 'li' | 'ol' | 'h'; from: number; words: Word[] }

/** Paragraphs, `- ` and `1. ` lists, `## ` headings, `**bold**`, and `[1]` or `[1, 2]` for the sources behind a claim. */
export function read(text: string): Block[] {
  let from = 0
  return text.trim().split(/\n+/).map((line) => {
    const mark = line.match(/^\s*(#+|-|\d+\.)\s+/)?.[1]
    const kind = !mark ? 'p' : mark[0] === '#' ? 'h' : mark === '-' ? 'li' : 'ol'
    let bold = false
    const words: Word[] = []
    for (const bit of line.replace(/^\s*(#+|-|\d+\.)\s+/, '').split(/(\*\*|\[\d+(?:\s*,\s*\d+)*\](?=\W|$))/)) {
      if (bit === '**') bold = !bold
      else if (/^\[\d/.test(bit)) words.push({ text: '', cites: bit.match(/\d+/g)!.map((n) => Number(n) - 1) })
      else {
        // A full stop after a chip stays with it, so it never starts a line.
        const last = words[words.length - 1], stop = last?.cites && bit.match(/^[.,;:!?)]+/)?.[0]
        if (stop) last.text = stop
        for (const w of bit.slice(stop ? stop.length : 0).match(/^\S+|\s*\S+/g) ?? []) words.push({ text: w, bold })
      }
    }
    const block: Block = { kind, from, words }
    from += words.length
    return block
  })
}

/** `after(ms, fn)`, and `clear()` for what has not run yet. */
export function useTimers() {
  let ids: ReturnType<typeof setTimeout>[] = []
  const clear = () => { ids.forEach(clearTimeout); ids = [] }
  onScopeDispose(clear)
  return { clear, after: (ms: number, fn: () => void) => { ids.push(setTimeout(fn, ms)) } }
}
export const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
