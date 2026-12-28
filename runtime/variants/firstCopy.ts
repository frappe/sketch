// The first copy of a set as the page reads, top to bottom, then left to right: a set drawn many times (a card in a v-for)
// shows one, whatever order the code mounts them in. Document order breaks ties, and decides for copies not laid out.
export function firstCopy(copies: (() => Element[])[]): Element[] {
  let best: Element[] = []
  let at = { y: Infinity, x: Infinity }
  for (const get of copies) {
    const els = get().filter((e) => e.isConnected)
    if (!els.length) continue
    const r = els[0].getBoundingClientRect()
    const here = r.width || r.height ? { y: Math.round(r.top), x: Math.round(r.left) } : { y: Infinity, x: Infinity }
    const before =
      here.y < at.y ||
      (here.y === at.y && here.x < at.x) ||
      (here.y === at.y && here.x === at.x && !!best.length && !!(best[0].compareDocumentPosition(els[0]) & Node.DOCUMENT_POSITION_PRECEDING))
    if (!best.length || before) {
      best = els
      at = here
    }
  }
  return best
}
