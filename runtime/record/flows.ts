// The flows written in src/flows, played. Each is checked, laid flat (the main path, then each choice's other ways) and
// run in a world of its own, with a still taken after every step. A way of a choice starts over and goes through the
// main path up to the choice, so what it does is never on top of what the first way did.
import { aim } from './aim'
import { act, doList, labelFor, layer, StepError } from './act'
import { still } from './capture'
import { letter } from './nos'
import { humanise, type Site } from './sitemap'
import type { Choice, Do, Flow, FlowDef, FlowStep, Fork, Snap, Step } from './types'
import { open, settled, type Env, type World } from './worlds'

const isChoice = (s: FlowStep | Choice): s is Choice => !!s && typeof s === 'object' && 'choice' in s
const idOf = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
const KEYS = ['go', 'click', 'open', 'type', 'write', 'upload', 'press', 'wait', 'scroll']
// What sketch/maps.py keeps of one flow.
const MOST_STEPS = 60
const LATE = 'there was no time left to play it. Fewer or shorter flows fit.'
export const stepKey = (flow: string, i: number) => `flow:${flow}:${i}`

// A flow is an agent's file, so any part of it can be anything. `wrong` is what is not right with a step's `do`: the step
// is there, says so, and does nothing.
type Written = FlowStep & { wrong?: string }
const text = (v: unknown) => (v == null || typeof v === 'object' ? '' : String(v))
function wrongIn(a: any): string {
  const key = a && typeof a === 'object' ? KEYS.find((k) => k in a) : undefined
  if (!key) return `do takes ${KEYS.join(', ')}, as in { click: 'Save' }, and got ${JSON.stringify(a)}.`
  if (key === 'scroll') return Number.isFinite(a.scroll) ? '' : 'scroll takes a number of pixels.'
  if (typeof a[key] !== 'string') return `${key} takes text in quotes, and got ${JSON.stringify(a[key])}.`
  if (key === 'type' && typeof a.into !== 'string') return `type needs into, the label of the field, as in { type: 'Asha', into: 'Name' }.`
  return ''
}
function stepOf(s: any): Written {
  const list = doList(s?.do) as unknown[]
  const wrong = list.map(wrongIn).find(Boolean)
  return { name: text(s?.name) || 'Step', ...(wrong ? { wrong } : { do: list as Do[] }), ...(s?.label ? { label: text(s.label) } : {}), ...(s?.note ? { note: text(s.note) } : {}) }
}

type Flat = { steps: Written[]; main: number; forks: Fork[]; problems: string[] }
function flat(def: FlowDef): Flat {
  const problems: string[] = []
  const steps: Written[] = []
  const forks: (Omit<Fork, 'paths'> & { ways: { label: string; steps: Written[]; back: string }[] })[] = []
  const read = (list: (FlowStep | Choice)[], where: string) => {
    for (const s of Array.isArray(list) ? list : []) {
      if (!isChoice(s)) {
        if (!s?.name) problems.push(`A step ${where} has no name.`)
        steps.push(stepOf(s))
        continue
      }
      const ways = (Array.isArray(s.ways) ? s.ways : []).filter((w) => w && typeof w === 'object')
      if (ways.length < 2) {
        problems.push(`The choice "${s.choice}" needs two ways or more.`)
        continue
      }
      if (!steps.length) {
        problems.push(`The choice "${s.choice}" comes first: a flow starts with a step.`)
        continue
      }
      if (forks.some((f) => f.after === steps.length - 1)) {
        problems.push(`The choice "${s.choice}" comes right after another one. Put the step between them that asks it, or make it a flow of its own.`)
        continue
      }
      const rest = ways.slice(1).map((w) => ({
        label: text(w.label),
        back: text(w.back),
        steps: (Array.isArray(w.steps) ? w.steps : [])
          .filter((x) => {
            if (isChoice(x)) problems.push(`The way "${w.label}" has a choice inside it. Write that as a flow of its own.`)
            return !isChoice(x)
          })
          .map(stepOf),
      }))
      if (ways[0].back) problems.push(`The way "${ways[0].label}" is the first, which carries on along the flow, so its back does nothing. Put it second.`)
      for (const w of rest) if (!w.steps.length && !w.back) problems.push(`The way "${w.label}" has no steps and does not go back to one.`)
      forks.push({ after: steps.length - 1, question: text(s.choice), first: text(ways[0].label), ways: rest })
      read(ways[0].steps ?? [], `of the way "${ways[0].label}"`)
    }
  }
  read(def.steps, 'of the flow')
  const main = steps.length
  const out: Fork[] = forks.map(({ ways, ...f }) => ({
    ...f,
    paths: ways.map((w) => {
      const from = steps.length
      steps.push(...w.steps)
      const back = w.back ? steps.slice(0, main).findIndex((s) => s.name === w.back) : -1
      if (w.back && back < 0) problems.push(`The way "${w.label}" goes back to "${w.back}", and no step has that name.`)
      return { label: w.label, from, count: steps.length - from, ...(back >= 0 ? { back } : {}) }
    }),
  }))
  return { steps, main, forks: out, problems }
}

// One run through a list of steps, from the start page. `keep` is called for the steps that are to be shown.
type Turn = { step: Written; keep?: (s: Partial<Step>, snap: Snap | null, moved?: boolean) => void; no: string }
async function play(env: Env, site: Site, start: string, turns: Turn[], end: number) {
  let world: World | null = null
  let broke = ''
  let was = ''
  let last: Turn | null = null
  const problems: string[] = []
  try {
    if (performance.now() < end) world = await open(env, start)
  } catch (e: any) {
    broke = `The start page ${start} did not open: ${e?.message ?? e}`
  }
  try {
    for (const { step, keep, no } of turns) {
      if (!broke && performance.now() > end) problems.push((broke = `Step ${no}, "${step.name}": ${LATE}`))
      if (broke) {
        keep?.({ skipped: true, problem: broke }, null)
        continue
      }
      const list = doList(step.do)
      const before = world!.error()
      let at: Step['at']
      let shifted = false
      try {
        if (step.wrong) throw new StepError(step.wrong)
        const { spot, moved } = aim(list)
        at = spot
        shifted = moved
        if (moved) last?.keep?.({}, await still(env))
        env.quiet()
        for (const a of list) {
          await act(a, world!.router)
          await settled(env)
        }
      } catch (e: any) {
        // Not only a StepError: a selector that is none, or a guard of the prototype's own that throws.
        broke = `Step ${no}, "${step.name}": ${e?.message ?? e}`
        problems.push(broke)
        keep?.({ problem: broke }, await still(env))
        continue
      }
      const wrong = world!.error()
      if (wrong && wrong !== before) problems.push(`Step ${no}, "${step.name}": the page has an error. ${wrong}`)
      const snap = await still(env)
      if (list.length && snap.html === was && !list.every((a) => 'wait' in a || 'scroll' in a)) problems.push(`Step ${no}, "${step.name}": the page looks the same after it.`)
      was = snap.html
      keep?.({ screen: site.at(world!.route()), path: world!.path(), overlay: !!layer(), ...(at ? { at } : {}) }, snap, shifted)
      last = { step, keep, no }
    }
  } finally {
    world?.end()
  }
  return problems
}

// `end` is when to stop, on performance.now()'s clock: what is not played by then says so, and the rest is kept.
export async function writtenFlows(env: Env, site: Site, end: number, keep: (key: string, s: Snap) => void): Promise<{ flows: Flow[]; problems: string[] }> {
  const flows: Flow[] = []
  const problems: string[] = []
  for (const [file, exported, broken] of env.flows()) {
    if (broken) {
      problems.push(`${file} does not load: ${broken}`)
      continue
    }
    const mod = exported as any
    const defs = [mod?.default ?? mod?.flow ?? mod?.flows].flat().filter(Boolean) as FlowDef[]
    if (!defs.length) problems.push(`${file} has no default export. It takes a flow: { name, start, steps }.`)
    for (const def of defs) {
      const say = (p: string) => problems.push(`${file}: ${p}`)
      const name = text(def.name)
      if (!name || !Array.isArray(def.steps) || !def.steps.length) {
        say('a flow needs a name and steps.')
        continue
      }
      let id = idOf(text(def.id) || (defs.length > 1 ? name : file.split('/').pop()!.replace(/\.\w+$/, ''))).slice(0, 100) || 'flow'
      while (flows.some((f) => f.id === id)) id += '-2'
      const f = flat(def)
      f.problems.forEach(say)
      if (f.steps.length > MOST_STEPS) {
        say(`"${name}" has ${f.steps.length} steps, and a flow holds ${MOST_STEPS}. Make it two.`)
        continue
      }
      if (!f.main) continue
      const start = text(def.start) || '/'
      const nos = names(f)
      const moved: boolean[] = []
      const steps: Step[] = f.steps.map((s) => ({
        name: s.name,
        screen: '',
        path: '',
        do: doList(s.do),
        label: s.label ?? labelFor(doList(s.do)),
        ...(s.note ? { note: s.note } : {}),
      }))
      const shown = (i: number): Turn => ({
        step: f.steps[i],
        no: nos[i],
        keep: (s, snap, shifted) => {
          Object.assign(steps[i], s)
          if (shifted !== undefined) moved[i] = shifted
          if (snap) keep(stepKey(id, i), snap)
        },
      })
      const quiet = (i: number): Turn => ({ step: f.steps[i], no: nos[i] })
      const run = async (turns: Turn[]) => (await play(env, site, start, turns, end)).forEach(say)
      await run(Array.from({ length: f.main }, (_, i) => shown(i)))
      for (const k of f.forks)
        for (const p of k.paths)
          if (p.count) await run([...Array.from({ length: k.after + 1 }, (_, i) => quiet(i)), ...Array.from({ length: p.count }, (_, i) => shown(p.from + i))])
      // Another way starts on the same picture as the first way: its place is on it only when the page was scrolled alike.
      for (const k of f.forks) for (const p of k.paths) if (p.count && !!moved[p.from] !== !!moved[k.after + 1]) delete steps[p.from].at
      flows.push({ id, name, goal: text(def.goal), role: text(def.role), source: 'written', file, steps, main: f.main, forks: f.forks })
    }
  }
  return { flows, problems: [...new Set(problems)] }
}

// "1", "2", and "3a", "3b" for the steps of the other ways after step 3.
export function names(f: { steps: unknown[]; main: number; forks: Fork[] }) {
  const out = Array.from({ length: f.main }, (_, i) => String(i + 1))
  for (const k of f.forks) {
    let n = 0
    for (const p of k.paths) for (let i = 0; i < p.count; i++) out[p.from + i] = `${k.after + 1}${letter(n++)}`
  }
  return out
}
export const titled = humanise
export type { Do }
