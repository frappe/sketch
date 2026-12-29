// What a hand draws on a screenshot: a loop around a place, and an arrow to it from the words in the margin. Worked out
// in px from where things are, and the same every time.
export type Box = { left: number; top: number; width: number; height: number }
export type Side = 'left' | 'right' | 'top' | 'bottom'
type Point = [number, number]

export const right = (box: Box) => box.left + box.width
export const bottom = (box: Box) => box.top + box.height
export const between = (low: number, n: number, high: number) => Math.max(low, Math.min(n, high))

// ---------------------------------------------------------------------- lines

// A stroke as the shape its ink leaves: a little heavier where the pen lands, thin where it lifts.
function ink(points: Point[]): string {
  const sides = points.map((point, i): [Point, Point] => {
    const [before, after] = [points[Math.max(0, i - 1)], points[Math.min(points.length - 1, i + 1)]]
    const [dx, dy] = [after[0] - before[0], after[1] - before[1]]
    const long = Math.hypot(dx, dy) || 1
    const done = i / (points.length - 1)
    const half = 0.75 - done * 0.2 + Math.sin(done * 9) * 0.08
    return [
      [point[0] - (dy / long) * half, point[1] + (dx / long) * half],
      [point[0] + (dy / long) * half, point[1] - (dx / long) * half],
    ]
  })
  const outline = [...sides.map(([one]) => one), ...sides.map(([, other]) => other).reverse()]
  return `M${outline.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L')}Z`
}

// Once around, starting on the left near the top corner, and a little past the start on the outside.
export function loop(box: Box): string {
  const { width, height } = box
  const corner = Math.min(width / 2, height / 2, 20)
  const [across, down, bend] = [width - 2 * corner, height - 2 * corner, (Math.PI / 2) * corner]
  const length = 2 * (across + down) + 4 * bend
  const arc = (x: number, y: number, from: number, d: number): Point => [x + corner * Math.cos(from + d / corner), y + corner * Math.sin(from + d / corner)]
  // The point `d` px clockwise from the end of the top left corner.
  const along = (d: number): Point => {
    d = ((d % length) + length) % length
    if (d < across) return [corner + d, 0]
    if ((d -= across) < bend) return arc(width - corner, corner, -Math.PI / 2, d)
    if ((d -= bend) < down) return [width, corner + d]
    if ((d -= down) < bend) return arc(width - corner, height - corner, 0, d)
    if ((d -= bend) < across) return [width - corner - d, height]
    if ((d -= across) < bend) return arc(corner, height - corner, Math.PI / 2, d)
    if ((d -= bend) < down) return [0, height - corner - d]
    return arc(corner, corner, Math.PI, d - down)
  }
  const past = Math.min(26, length * 0.08)
  const start = -bend - Math.min(8, down / 2)
  const steps = Math.ceil((length + past) / 5)
  const points = Array.from({ length: steps + 1 }, (_, i): Point => {
    const done = i / steps
    const [x, y] = along(start + done * (length + past))
    const [fromMiddle, fromCentre] = [x / width - 0.5, y / height - 0.5]
    // Never quite straight, and further out by the time it comes round again.
    const out = done * 5 + Math.sin(done * 17) * 1.1
    return [box.left + x + fromMiddle * 2 * out, box.top + y + fromCentre * 2 * out - fromMiddle * 3]
  })
  return ink(points)
}

export function arrow(from: Point, to: Point): string {
  const [dx, dy] = [to[0] - from[0], to[1] - from[1]]
  const long = Math.hypot(dx, dy) || 1
  const bow = Math.min(22, long * 0.18) * (dx * dy > 0 ? 1 : -1)
  const turn: Point = [from[0] + dx * 0.5 - (dy / long) * bow, from[1] + dy * 0.5 + (dx / long) * bow]
  const line = Array.from({ length: 25 }, (_, i): Point => {
    const t = i / 24
    const at = (n: 0 | 1) => (1 - t) ** 2 * from[n] + 2 * t * (1 - t) * turn[n] + t ** 2 * to[n]
    return [at(0), at(1)]
  })
  const heading = Math.atan2(to[1] - turn[1], to[0] - turn[0])
  const barb = (angle: number, size: number): Point => [to[0] - size * Math.cos(heading + angle), to[1] - size * Math.sin(heading + angle)]
  return ink(line) + ink([barb(0.55, 13), to]) + ink([to, barb(-0.45, 12)])
}

// --------------------------------------------------------------- the margins

const MARGIN = 212
const REACH = 40
// Longer than any screen, a phone's too: a whole page. It would be a sliver at the height of a window.
const LONG = 0.45
const READABLE = 560

type Size = { width: number; height: number }

// Where along a margin of `room` px each note starts, so that none covers another. Notes that want the same place form a
// stack around it, so none is pushed further from what it is about than it has to be.
function apart(wanted: { middle: number; size: number }[], gap: number, room: number): number[] {
  const order = wanted.map((_, i) => i).sort((a, b) => wanted[a].middle - wanted[b].middle)
  const stacks: { notes: number[]; start: number; size: number }[] = []
  const stackOf = (notes: number[]) => {
    let size = 0
    let sum = 0
    for (const i of notes) {
      sum += wanted[i].middle - wanted[i].size / 2 - size
      size += wanted[i].size + gap
    }
    return { notes, start: Math.max(0, Math.min(sum / notes.length, room - size + gap)), size }
  }
  for (const i of order) {
    let stack = stackOf([i])
    while (stacks.length && stacks.at(-1)!.start + stacks.at(-1)!.size > stack.start) stack = stackOf([...stacks.pop()!.notes, ...stack.notes])
    stacks.push(stack)
  }

  const starts: number[] = []
  for (const stack of stacks) {
    let next = stack.start
    for (const i of stack.notes) {
      starts[i] = next
      next += wanted[i].size + gap
    }
  }
  return starts
}

export type Drawing = { picture: Box; height: number; notes: { side: Side; box: Box; place: Box; from: Point; to: Point }[] }

// The picture with a margin on each side that has a note, `sizes` the words of each note, and `places` what they are
// about, as shares of the picture.
// No taller than `limit`, so the whole of it is seen at once.
export function lay(sides: Side[], sizes: Size[], places: Box[], width: number, ratio: number, limit: number): Drawing {
  const on = (side: Side) => sides.flatMap((one, i) => (one === side ? [i] : []))
  const tallest = (side: Side) => Math.max(0, ...on(side).map((i) => sizes[i].height + REACH))
  const margins = [on('left').length ? MARGIN : 0, on('right').length ? MARGIN : 0]
  const room = width - margins[0] - margins[1]
  const wide = Math.min(room, ratio < LONG ? Math.max(limit * ratio, READABLE) : limit * ratio)
  const picture = { left: margins[0] + (room - wide) / 2, top: tallest('top'), width: wide, height: wide / ratio }
  const height = bottom(picture) + tallest('bottom')

  const boxes = places.map((place) => ({
    left: picture.left + place.left * picture.width - 5,
    top: picture.top + place.top * picture.height - 5,
    width: place.width * picture.width + 10,
    height: place.height * picture.height + 10,
  }))
  const starts: number[] = []
  for (const side of ['left', 'right', 'top', 'bottom'] as const) {
    const level = side === 'top' || side === 'bottom'
    const here = on(side)
    const wanted = here.map((i) =>
      level ? { middle: boxes[i].left + boxes[i].width / 2, size: sizes[i].width } : { middle: boxes[i].top + boxes[i].height / 2, size: sizes[i].height },
    )
    apart(wanted, level ? 28 : 18, level ? width : height).forEach((start, n) => (starts[here[n]] = start))
  }

  const notes = sides.map((side, i) => {
    const [size, box, start] = [sizes[i], boxes[i], starts[i]]
    const place = {
      left: { ...size, left: picture.left - 28 - size.width, top: start },
      right: { ...size, left: right(picture) + 28, top: start },
      top: { ...size, left: start, top: picture.top - REACH - size.height },
      bottom: { ...size, left: start, top: bottom(picture) + REACH },
    }[side]
    const [x, y] = [place.left + size.width / 2, place.top + size.height / 2]
    const nearX = between(box.left + box.width * 0.2, x, box.left + box.width * 0.8)
    const nearY = between(box.top + box.height * 0.2, y, box.top + box.height * 0.8)
    const [from, to] = {
      left: [[right(place) + 6, y], [box.left - 7, nearY]],
      right: [[place.left - 8, y], [right(box) + 9, nearY]],
      top: [[between(place.left + 12, nearX, right(place) - 12), bottom(place) + 5], [nearX, box.top - 7]],
      bottom: [[between(place.left + 12, nearX, right(place) - 12), place.top - 5], [nearX, bottom(box) + 9]],
    }[side] as [Point, Point]
    return { side, box, place, from, to }
  })
  return { picture, height, notes }
}

const cross = (a: Point, b: Point, c: Point, d: Point) => {
  const turn = (p: Point, q: Point, r: Point) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) > 0
  return turn(a, b, c) !== turn(a, b, d) && turn(c, d, a) !== turn(c, d, b)
}
const through = (from: Point, to: Point, box: Box) =>
  cross(from, to, [box.left, box.top], [right(box), bottom(box)]) || cross(from, to, [right(box), box.top], [box.left, bottom(box)])

// How hard a drawing is to read: long arrows, arrows over another note's place, arrows over each other, and a crowded margin.
function mess({ notes }: Drawing): number {
  let sum = 0
  notes.forEach((note, i) => {
    sum += Math.hypot(note.to[0] - note.from[0], note.to[1] - note.from[1])
    sum += 45 * notes.filter((other) => other.side === note.side).length
    notes.forEach((other, n) => {
      if (n === i) return
      if (through(note.from, note.to, other.box)) sum += 400
      if (n > i && cross(note.from, note.to, other.from, other.to)) sum += 400
    })
  })
  return sum
}

// Each note goes to the margin where the whole is easiest to read. One at a time moves to a better one, until none is.
export function arrange(sizes: Size[], places: Box[], width: number, ratio: number, limit: number): Drawing {
  const all: Side[] = ['left', 'right', 'top', 'bottom']
  let sides = places.map((place): Side => (place.left + place.width / 2 < 0.5 ? 'left' : 'right'))
  let best = lay(sides, sizes, places, width, ratio, limit)
  for (let round = 0; round < 6; round++) {
    const before = best
    for (let i = 0; i < sides.length; i++) {
      for (const side of all) {
        const tried = sides.map((one, n) => (n === i ? side : one))
        const drawing = lay(tried, sizes, places, width, ratio, limit)
        if (mess(drawing) < mess(best) - 1) [sides, best] = [tried, drawing]
      }
    }
    if (best === before) break
  }
  return best
}
