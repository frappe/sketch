// Flows for a prototype that has none written: found by using it. From each screen the recorder presses what looks like a
// job ("New order", "Approve"), fills in what opens, and goes on as a person would until something comes of it: a toast,
// another screen, a closed dialog. Where two buttons say the two answers to one question (Approve and Reject), or a
// screen offers a few ways to go on, each is tried, and the flow splits there.
//
// What it finds is a first draft, and the map says so. A flow the agent wrote (src/flows) is always better: once a
// prototype has one, nothing is looked for here.
import { aim } from './aim'
import { act, CONTROL, find, isOff, labelOf, layer, norm, openerNow, StepError, textFields, visible, words } from './act'
import { still } from './capture'
import { stepKey } from './flows'
import type { Site } from './sitemap'
import type { Do, Flow, Fork, Screen, Snap, Spot, Step } from './types'
import { open, settled, type Env, type World } from './worlds'

const MOST = 16
// Enough for a form of five pages, each filled in and sent on.
const STEPS = 14

// ---- What a control is, from its words and its looks -----------------------------------------
const START =
  /^(\+\s*)?(new|add|create|apply|request|invite|book|schedule|start|compose|write|raise|report|register|sign up|submit|upload|import|assign|approve|reject|review|reply|send|pay|checkout|buy|order|publish|merge|resolve|close|cancel (order|booking|request|subscription)|refund|transfer|convert|enrol|join|leave|connect|deploy|set up|setup|get started|begin|edit|change|update|claim|record|log|mark|move|renew|upgrade|generate|run|share|place|check ?in|check ?out|confirm)\b/i
const ON = /^(continue|next|get started|start|proceed|finish|done|submit|confirm|save|create|add|send|place|pay|book|publish|apply|invite|import|upload|update|approve|sign|log ?in|register|join|review|checkout|go|yes|ok|okay|got it|request|assign|connect|verify|complete|set up|schedule|merge|convert|reply|post|share|move|delete|remove|close|record|generate|run|select|choose|use|open|buy|order|accept|allow|reject|decline|deny|refund|leave|archive|resolve|mark|e-?sign|join)\b/i
// What finishes a form, before the buttons in it that add one more of something, and before another way to do it all.
const ENDS = /^(create|save|submit|send|confirm|done|finish|place|pay|publish|book|apply|continue|next|log ?in|sign (in|up)|register|complete|update)\b/i
const MORE = /^(\+|add|new|upload|import|attach)\b/i
const ELSEWHERE = /\b(with|via|using) (google|github|gitlab|microsoft|apple|facebook|linkedin|slack|sso|saml|frappe)\b/i
// Only where it is all a layer offers: beside other things it is a tool, not the way on.
const TOOL = /^(remove|delete|open|edit|select|choose|use|run|connect|upload|import|add (a|another)|copy)\b/i
const OFF = /^(cancel|close|back|dismiss|not now|no,? thanks|skip|discard|previous|reset|clear|undo|learn more|help|×|x)$/i
const DULL =
  /^(search|filter|filters|sort|(close|cancel) (and|without) .*|discard .*|sort by|group by|columns|view|refresh|reload|export|print|download|copy|copy link|undo|redo|expand|collapse|more|menu|options|settings|see all|view all|show (more|less|all)|load more|previous|next|today|day|week|month|year|all|sort\b.*|order\b.*(flip|asc|desc).*|list|board|grid|table|kanban|calendar|bold|italic|underline|toggle.*|close|cancel|back|dismiss|profile|account|log ?out|sign out|notifications?|help|.{1,2})$/i
// Buttons that answer one question in different ways.
const ANSWERS: [RegExp, RegExp, string][] = [
  [/^(approve|accept|verify|allow|grant|confirm|yes|agree|move to|shortlist|hire|apply)\b/i, /^(reject|decline|deny|refuse|disapprove|request changes|send back|return|revoke|no|discard|dismiss|ignore|disagree)\b/i, 'decision'],
  [/^(submit|send|publish|post|place|merge|create|save)\b/i, /^(save (as )?draft|save for later|schedule|send later|hold|request changes|close without|save and (add|new))/i, 'save'],
  [/^(resolve|complete|mark .*(done|complete|resolved|won|paid))\b/i, /^(reopen|escalate|assign|mark .*(lost|failed|unpaid|open)|on hold|reject)\b/i, 'outcome'],
  [/^(check ?in|join|renew|upgrade|keep|pay)\b/i, /^(check ?out|leave|cancel|downgrade|remove|refund)\b/i, 'choice'],
]

// How light a computed colour is, 0 to 1. Chrome writes the same colour as `rgb(23, 23, 23)`, or, from a token in oklch or a
// color-mix(), as `color(srgb 0.09 0.09 0.09)` or `oklch(0.2 0 0)`. Null for one that is see-through.
export const lum = (c: string) => {
  const m = c.replace(/^color\(\S+/, '').match(/-?[\d.]+(?:e-?\d+)?/g)?.map(Number)
  if (!m || (m.length > 3 && m[3] < 0.5)) return null
  if (/^(ok)?(lab|lch)/.test(c)) return c.startsWith('ok') ? m[0] : m[0] / 100
  return (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / (c.startsWith('color(') ? 1 : 255)
}
// The one button a page wants pressed: filled, with light words on it (or dark ones, in the dark).
function solid(e: Element) {
  const cs = getComputedStyle(e)
  const back = lum(cs.backgroundColor)
  const ink = lum(cs.color)
  return back !== null && ink !== null && back < 0.62 && ink > 0.85
}
const BAR = 'nav,aside,[role=navigation],[data-sidebar],[class*=sidebar i],[data-sonner-toaster]'
// What a button says: its first line, when it is a card of several.
const said = (e: Element) => {
  const lines = ((e as HTMLElement).innerText || '').split('\n').map((l) => l.trim()).filter(Boolean)
  return (lines.length > 1 && lines[0].length > 2 ? lines[0] : words(e)).replace(/^\+\s*/, '').slice(0, 60)
}
const uniq = (list: HTMLElement[]) => list.filter((e, i) => list.findIndex((o) => norm(said(o)) === norm(said(e))) === i)
// Two buttons stand together when little else does around both.
function together(a: HTMLElement, b: HTMLElement) {
  let box = a.parentElement
  while (box && !box.contains(b)) box = box.parentElement
  return !!box && box.querySelectorAll('button,[role=button],a[href]').length <= 8
}
const short = (e: Element) => said(e).split(' ').length <= 5
// A link that leaves the prototype is the end of what can be shown.
const leaves = (e: Element) => {
  const a = e.closest('a[href]')
  return !!a && !(a.getAttribute('href') ?? '').startsWith('#')
}
// A button hidden from a screen reader is a drawing of one: the preview of a page, beside the form that makes it.
const buttons = (scope: ParentNode) =>
  [...scope.querySelectorAll<HTMLElement>('button,[role=button],[role=menuitem],a[href],input[type=submit]')].filter((e) => visible(e) && !e.closest('[aria-hidden=true]') && !leaves(e) && (scope !== document.body || !e.closest(BAR)) && !!said(e))

// The words that find this very control again, in a new run.
export function specOf(e: HTMLElement): Do | null {
  const w = words(e)
  if (!w) return null
  const short = w.length > 60 ? w.slice(0, 40).replace(/\s\S*$/, '') : `=${w}`
  for (let nth = 0; nth < 6; nth++) if (find(short, nth) === e) return nth ? { click: short, nth } : { click: short }
  return null
}

// ---- Filling in ------------------------------------------------------------------------------
const NAMES: [RegExp, string][] = [
  [/e-?mail/i, 'asha@example.com'],
  [/pass ?word|passcode/i, 'Sample-pass-1'],
  [/phone|mobile|whats/i, '9876543210'],
  [/url|website|link|domain/i, 'https://example.com'],
  [/\b(otp|pin)\b|code\b/i, '1234'],
  [/\b(amount|price|cost|budget|rate|salary|fees?|total)\b/i, '1200'],
  [/\b(qty|quantity|count|number|seats|days|hours|age|limit)\b/i, '2'],
  [/first name/i, 'Asha'],
  [/last name|surname/i, 'Rao'],
  [/company|organi[sz]ation|workspace|team|account name/i, 'Northwind Traders'],
  [/title|subject|headline/i, 'Quarterly review'],
  [/name\b|\b(who|customer|contact|person)\b/i, 'Asha Rao'],
  [/\b(city|location|address|place)\b/i, 'Mumbai'],
  [/reason|note|comment|description|message|details|remarks|reply|about/i, 'Sharing the details here so everyone has them.'],
]
const ASKS = /^(enter|type|add|search|select|choose|pick|write|your|what|how|why|who|when|where|optional|leave|describe|tell|say|ask|give|set|paste|find|name|title|email|description|label|value|untitled|no|new|message|reply|comment|send|share|start|use|anything|any)\b|(\.\.\.|…|\?|:)$|^[\dx\s/:.+-]+$|(d{2}|m{2}|y{4})/i
const PERSON = /\b(full|your|contact|customer|user|member|employee|attendee|guest|learner|student|patient|candidate|agent|lead|person|people|invite|referr?al|refer|profile|owner|manager|driver|teacher|author|speaker|card ?holder|sign (up|in)|account|joiner|who)s?\b/i
function valueFor(f: HTMLInputElement) {
  const day = new Date(Date.now() + 7 * 864e5).toISOString()
  if (f.type === 'date') return day.slice(0, 10)
  if (f.type === 'datetime-local') return day.slice(0, 16)
  if (f.type === 'time') return '10:00'
  if (f.type === 'month') return day.slice(0, 7)
  if (f.type === 'email') return 'asha@example.com'
  if (f.type === 'url') return 'https://example.com'
  if (f.type === 'tel') return '9876543210'
  if (f.maxLength === 1) return '1'
  // The designer's own example, when the placeholder is one: "Frappe Conf 2027", not "Enter a name".
  const given = f.type === 'text' || f.tagName === 'TEXTAREA' ? f.placeholder.replace(/^e\.?g\.?,?:?\s*/i, '').trim() : ''
  if (/^[\p{Lu}\d].{2,79}$/u.test(given) && !ASKS.test(given) && norm(given) !== norm(labelOf(f)) && !(f.maxLength > 0 && given.length > f.maxLength)) return given
  const label = `${labelOf(f)} ${f.name}`.trim() || f.placeholder
  let hit = NAMES.find(([re]) => re.test(label))?.[1]
  // An event, a category or a project is not called after a person.
  if (hit === 'Asha Rao' && /\bname\b/i.test(label) && !PERSON.test(`${label} ${(layer() ? titleOf(layer()!) : headingNow()).replace(/\byour\b/gi, '')}`)) hit = 'Autumn launch'
  if (f.type === 'number') return hit && /^\d+$/.test(hit) ? hit.slice(0, 6) : '2'
  const v = hit ?? (f.tagName === 'TEXTAREA' ? 'Sharing the details here so everyone has them.' : 'Sample')
  return f.maxLength > 0 ? v.slice(0, f.maxLength) : v
}
// What a form puts after the name of a field that has to be filled in, for the eye and for a screen reader.
const REQUIRED = /\s*\*(\s*\(required\))?$/i
const isSearch = (f: HTMLInputElement) => f.type === 'search' || /search|filter|find\b/i.test(`${labelOf(f)} ${f.placeholder}`) || f.getAttribute('role') === 'combobox'
const blanks = (scope: ParentNode) => textFields(scope).filter((f) => !isSearch(f) && !(scope === document.body && f.closest(BAR)))

// A select or a date that is required and still empty. A form that says so on submit does not turn its button off first.
const mustPick = (scope: ParentNode) =>
  [...scope.querySelectorAll<HTMLElement>('[role=combobox][aria-required=true],[aria-haspopup][aria-required=true],[aria-haspopup][data-required=true]')]
    .filter((e) => visible(e) && !isOff(e) && (e.hasAttribute('data-placeholder') || (e instanceof HTMLInputElement && !e.value)))
    .slice(0, 6)
const unfilled = (scope: ParentNode) => blanks(scope).filter((f) => !f.value).length + mustPick(scope).length
function specOfPicker(e: HTMLElement): Do | null {
  const open = labelOf(e as HTMLInputElement).replace(REQUIRED, '')
  if (!open) return null
  for (let nth = 0; nth < 4; nth++) if (openerNow(open, nth) === e) return nth ? { open, nth } : { open }
  return specOf(e)
}
// The first option of what is open, or a day next week.
function choiceNow(): HTMLElement | undefined {
  const all = [...document.querySelectorAll<HTMLElement>('[role=option],[role=gridcell]')].filter((e) => visible(e) && !isOff(e) && !e.hasAttribute('data-outside-view'))
  const day = new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10)
  return all.find((e) => e.getAttribute('role') === 'option' || (e.dataset.value ?? '') >= day) ?? all[all.length - 1]
}

// ---- Walking ---------------------------------------------------------------------------------
type Seen = { name: string; do: Do[]; label: string; screen: string; path: string; overlay: boolean; snap: Snap; toast: string; at?: Spot; moved: boolean }
type End = 'done' | 'stuck' | 'refused'
type Rival = { spec: Do; label: string }
type Walk = { seen: Seen[]; end: End; splits: { at: number; question: string; first: string; rivals: Rival[] }[] }

const scopeNow = (): HTMLElement => layer() ?? document.body
export const titleOf = (l: HTMLElement) => {
  const by = l.getAttribute('aria-labelledby')
  const t = (by && document.getElementById(by)?.innerText) || l.querySelector<HTMLElement>('h1,h2,h3,[data-dialog-title]')?.innerText || ''
  return (t.split('\n').find((l) => l.trim()) ?? '').replace(/\s+/g, ' ').trim().slice(0, 48)
}
const toastNow = () => (document.querySelector<HTMLElement>('[data-sonner-toast]:not([data-removed=true]) [data-title],[data-sonner-toast]:not([data-removed=true])')?.innerText ?? '').split('\n')[0].trim().slice(0, 60)
// The page says no: something is missing or wrong. That is not where a flow ends.
const NO = /^(please|fix|enter|add|select|choose|pick|fill|complete)\b.*\b(first|before|valid|required|missing|field|fields|least|above|all|a|an|the)\b|\b(is|are) (required|missing|invalid)\b|\b(invalid|required|can(no|')t|cannot|failed|must)\b/i
// "The next screen is not designed yet": the prototype's own way to say there is nothing after this.
const EMPTY = /\bnot (designed|built|made|in this prototype|part of|available|wired)|\bisn.t (designed|built|made|part|wired|available)|\bwould (open|go|take|be|start|show)\b|coming soon|prototype (only|does)|\bdemo only/i
const refused = () => {
  const t = document.querySelector<HTMLElement>('[data-sonner-toast]:not([data-removed=true])')
  return !!t && (t.dataset.type === 'error' || NO.test(toastNow()) || EMPTY.test(toastNow()))
}
// The same said in the page: an alert that was not there before.
const alertNow = () => [...document.querySelectorAll<HTMLElement>('[role=alert]')].filter((e) => visible(e) && !e.closest('[data-sonner-toaster]')).map((e) => e.innerText.replace(/\n+/g, '\n').trim()).filter(Boolean).join('\n')
const saysNo = (text: string) => NO.test(text.replace(/\n/g, ' ')) || /\b(could not|couldn.t|error|went wrong)\b/i.test(text)
// What the page is about right now: the heading of its main part. A form of several pages at one address changes it.
const headingNow = () => {
  const all = [...document.querySelectorAll<HTMLElement>('h1,h2,[role=heading]')].filter((h) => visible(h) && !h.closest(BAR))
  return ((all.find((h) => h.tagName === 'H1') ?? all[0])?.innerText ?? '').replace(/\s+/g, ' ').trim().slice(0, 48)
}
// Where a button is pressed: "Continue" on the second page of a form is not the "Continue" of the first. Another page has
// another heading; for a button that says it goes on, other fields will do.
const placeNow = (label: string) => {
  const fields = /^(continue|next|proceed)\b|\b(continue|next)$/i.test(label) ? [...scopeNow().querySelectorAll<HTMLElement>('label,legend')].map((l) => norm(l.innerText)).join(',') : ''
  return `${layer() ? titleOf(layer()!) : headingNow()}|${!!layer()}|${fields}`
}
const sign = () => `${location.hash}|${layer() ? 'L' : ''}|${document.body.innerText.length}|${norm(scopeNow().innerText).slice(0, 4000)}`

export class Walker {
  seen: Seen[] = []
  splits: Walk['splits'] = []
  // What was pressed where, so it is not pressed for ever.
  pressed = new Set<string>()
  // The alert that the last press brought up.
  alert = ''
  // Where the first thing after the last picture was done.
  aimed: ReturnType<typeof aim> | null = null
  constructor(
    private env: Env,
    private site: Site,
    private world: World,
    private time: () => boolean = () => true,
  ) {}

  async take(name: string, list: Do[], label: string) {
    // "Opens Inbox" twice says nothing: the second is what was pressed there.
    if (label && label !== 'Fill in' && this.seen[this.seen.length - 1]?.name === name) name = label
    const snap = await still(this.env)
    this.seen.push({ name, do: list, label, screen: this.site.at(this.world.route()), path: this.world.path(), overlay: !!layer(), snap, toast: toastNow(), at: this.aimed?.spot, moved: !!this.aimed?.moved })
    this.aimed = null
  }
  screenName() {
    return this.site.screens.find((s) => s.id === this.site.at(this.world.route()))?.name ?? 'the page'
  }
  async do(a: Do) {
    if (!this.time()) throw new Error('no time left')
    if (!this.aimed) {
      this.aimed = aim([a])
      const last = this.seen[this.seen.length - 1]
      if (this.aimed.moved && last && !last.toast) last.snap = await still(this.env)
    }
    await act(a, this.world)
    await settled(this.env, 900)
  }

  // What the person sees now, as a step's name.
  here(was: { path: string; layer: boolean; heading: string }, label: string) {
    const toast = toastNow()
    if (toast) return toast
    const l = layer()
    // What a dialog that just opened has to say is a part of it, and its title names it.
    if (this.alert && !(l && !was.layer)) return this.alert.split('\n')[0].slice(0, 60)
    if (l) return titleOf(l) || (l.getAttribute('role') === 'menu' ? 'Picks from the menu' : label)
    if (this.world.path() !== was.path) return `Opens ${this.screenName()}`
    const heading = headingNow()
    if (!was.layer && heading && heading !== was.heading) return heading
    return was.layer ? `Back on ${this.screenName()}` : label
  }

  async press(spec: Do, label: string) {
    const was = { path: this.world.path(), layer: !!layer(), heading: headingNow() }
    const place = placeNow(label)
    const before = sign()
    const alert = alertNow()
    this.env.quiet()
    await this.do(spec)
    // What the next page has to say is no answer to this press.
    this.alert = this.world.path() === was.path ? alertNow() : ''
    if (this.alert === alert) this.alert = ''
    if (sign() === before && !toastNow()) return false
    this.pressed.add(`${was.path}|${place}|${norm(label)}`)
    await this.take(this.here(was, label), [spec], label)
    return true
  }

  // Every empty field, then what a form will not go on without: a pick, a tick, a card.
  async fill(commit: () => HTMLElement | undefined) {
    const list: Do[] = []
    const scope = scopeNow()
    for (const f of blanks(scope).filter((f) => !f.value).slice(0, 12)) {
      if (!f.isConnected) continue
      const into = labelOf(f).replace(REQUIRED, '')
      if (!into) continue
      const same = blanks(scope).filter((o) => labelOf(o).replace(REQUIRED, '') === into)
      const nth = same.indexOf(f)
      const a: Do = nth > 0 ? { type: valueFor(f), into, nth } : { type: valueFor(f), into }
      try {
        await this.do(a)
        list.push(a)
      } catch (e) {
        if (!(e instanceof StepError)) throw e
      }
      if (scopeNow() !== scope && !scope.isConnected) break
    }
    for (const c of mustPick(scopeNow())) {
      // Picking the first day of a trip can fill in the last.
      if (!mustPick(scopeNow()).includes(c)) continue
      const open = specOfPicker(c)
      if (!open) continue
      await this.do(open)
      const o = choiceNow()
      const pick = o && specOf(o)
      if (pick) {
        await this.do(pick)
        list.push(open, pick)
      }
      if (c.getAttribute('aria-expanded') === 'true') await this.do({ press: 'Escape' })
    }
    const waits = () => {
      const b = commit()
      return !!b && isOff(b)
    }
    if (waits()) {
      for (const c of [...scopeNow().querySelectorAll<HTMLElement>('[role=combobox],button[aria-haspopup=listbox],button[aria-haspopup=menu]')].filter((e) => visible(e) && !isOff(e) && !textFields(e).length).slice(0, 5)) {
        const spec = specOf(c)
        if (!spec) continue
        await this.do(spec)
        const o = [...document.querySelectorAll<HTMLElement>('[role=option],[role=menuitem],[role=menuitemradio]')].filter((e) => visible(e) && !isOff(e))[0]
        const pick = o && specOf(o)
        if (!pick) {
          await this.do({ press: 'Escape' })
          continue
        }
        await this.do(pick)
        list.push(spec, pick)
        if (!waits()) break
      }
    }
    if (waits()) {
      for (const c of [...scopeNow().querySelectorAll<HTMLElement>('[role=radio],[role=checkbox],input[type=checkbox],input[type=radio],[role=option],[aria-pressed]')].filter((e) => visible(e) && !isOff(e)).slice(0, 6)) {
        const spec = specOf(c)
        if (!spec) continue
        await this.do(spec)
        list.push(spec)
        if (!waits()) break
      }
    }
    if (waits() && scopeNow().querySelector('input[type=file]')) {
      const a: Do = { upload: '' }
      await this.do(a)
      list.push(a)
    }
    return list
  }

  // The button that goes on from here, and the ones that answer the same question another way.
  next(): { on?: HTMLElement; rivals: HTMLElement[]; question: string } {
    const scope = scopeNow()
    const inLayer = scope !== document.body
    const all = buttons(scope).filter((e) => !OFF.test(said(e)))
    if (inLayer && scope.getAttribute('role') === 'menu') {
      const items = all.filter((e) => e.getAttribute('role') === 'menuitem' && !isOff(e))
      return { on: items.find((e) => START.test(said(e))) ?? items[0], rivals: [], question: '' }
    }
    for (const [yes, no] of ANSWERS) {
      const a = all.find((e) => yes.test(said(e)) && short(e))
      const b = a ? uniq(all.filter((e) => e !== a && no.test(said(e)) && short(e) && together(a, e))) : []
      if (a && b.length) return { on: a, rivals: b.slice(0, 2), question: ask(a, b[0], inLayer ? titleOf(scope) : this.screenName()) }
    }
    const same = inLayer ? [] : sameQuestion()
    if (same.length) return { on: same[0], rivals: same.slice(1), question: headingOver(same[0]) }
    const form = inLayer || blanks(scope).length > 0
    const go = all.filter((e) => ON.test(said(e)) && !DULL.test(said(e).replace(/^next$/i, '')))
    // The button that opened this ("Log in", then a password) is the one that sends it.
    const again = new Set(this.seen.map((s) => norm(s.label)))
    const rank = (e: HTMLElement) =>
      (ELSEWHERE.test(said(e)) ? -8 : 0) + (solid(e) ? 4 : 0) + (form && ENDS.test(said(e)) ? 2 : 0) + (form && !inLayer && MORE.test(said(e)) ? -3 : 0) + (form && again.has(norm(said(e))) ? 1 : 0)
    // The last one of the best: a form is sent from its end.
    const best = (list: HTMLElement[]) => list.reduce<HTMLElement | undefined>((a, e) => (a && rank(a) > rank(e) ? a : e), undefined)
    const plain = form ? go.filter((e) => !TOOL.test(said(e)) || go.length === 1) : []
    const on = best([...go.filter(solid), ...plain])
    // A few cards side by side, each a way to go on.
    if (inLayer && !on) {
      const cards = ways(scope)
      if (cards.length > 1) return { on: cards[0], rivals: cards.slice(1, 3), question: titleOf(scope) || 'Which way?' }
    }
    return { on, rivals: [], question: '' }
  }

  // `there` ends it early, when what it was after is reached.
  async go(until = STEPS, there?: () => boolean): Promise<End> {
    while (this.seen.length < until) {
      if (there?.()) return 'done'
      const last = this.seen[this.seen.length - 1]
      const inLayer = !!layer()
      let { on, rivals, question } = this.next()
      // A toast, with nothing more open: that was the job.
      if (refused() || saysNo(this.alert)) return 'refused'
      if (last.toast && !inLayer && !there) return 'done'
      // The last page of a form of several may have nothing left to fill in: "Continue", "Continue", "Create event".
      const paged = /^(continue|next|proceed)\b/i.test(last.label) && last.screen === this.seen[this.seen.length - 2]?.screen
      const isForm = inLayer || (paged && !!on && solid(on) && ENDS.test(said(on))) || unfilled(document.body) > 0 || (!!on && /^(continue|next|proceed|finish|submit|place|pay|confirm|get started)\b/i.test(said(on)) && solid(on))
      if (!isForm && !rivals.length && !(there && on)) return this.seen.length > 2 || last.screen !== this.seen[0].screen ? 'done' : 'stuck'
      const filled = await this.fill(() => this.next().on)
      if (filled.length) await this.take(fillName(filled), filled, 'Fill in')
      ;({ on, rivals, question } = this.next())
      if (!on || isOff(on)) return 'stuck'
      const spec = specOf(on)
      if (!spec) return 'stuck'
      const label = said(on)
      if (this.pressed.has(`${this.world.path()}|${placeNow(label)}|${norm(label)}`)) return 'stuck'
      if (rivals.length) this.splits.push({ at: this.seen.length - 1, question, first: label, rivals: rivals.map((e) => ({ spec: specOf(e)!, label: said(e) })).filter((r) => r.spec) })
      const n = this.seen.length
      if (!(await this.press(spec, label))) return 'stuck'
      const now = this.seen[n]
      if (refused() || saysNo(this.alert)) return 'refused'
      // Said to be done, whatever is still open.
      if (now.toast && !there) return 'done'
      if (!there && !layer() && (now.toast || inLayer || now.screen !== last.screen)) {
        // A page that goes on to another form is a longer job; anything else is where it ends. One lone field is a
        // place to write a message, or to look something up.
        const more = this.next()
        const on = more.on && (unfilled(document.body) > 1 || /^(continue|next|proceed|finish)\b/i.test(said(more.on)))
        if (now.toast || !on || now.screen === this.seen[0].screen) return 'done'
      }
    }
    return 'done'
  }
}

const fillName = (list: Do[]) => {
  const one = list.length === 1 && 'type' in list[0] ? list[0].into : ''
  // A field that is a question or a call ("Write a post") says it all.
  if (one && one.length < 48 && /^(write|add|enter|type|describe|tell|say|ask|what|why|how|who|when|where)\b/i.test(one)) return one
  return one && one.length < 28 ? `Fills in ${one.charAt(0).toLowerCase()}${one.slice(1)}` : 'upload' in list[0] ? 'Adds a file' : 'Fills in the details'
}
function ask(a: HTMLElement, b: HTMLElement, about: string) {
  const few = (e: HTMLElement) => said(e).split(' ').slice(0, 3).join(' ')
  const q = `${few(a)} or ${few(b).toLowerCase()}?`
  return q.length <= 44 ? q : about ? `${about.slice(0, 30)}?` : 'Which way?'
}
const headingOver = (e: HTMLElement) => {
  const all = [...document.querySelectorAll<HTMLElement>('h1,h2,h3')].filter((h) => visible(h) && h.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING)
  const t = (all.pop()?.innerText ?? '').replace(/\s+/g, ' ').trim()
  return t && t.length <= 34 ? (/\?$/.test(t) ? t : `${t}: which way?`) : 'Which way?'
}
// Buttons side by side that start with the same words ("Set up with Flow", "Set up myself"), or are cards of one shape:
// ways to do one thing.
function sameQuestion(): HTMLElement[] {
  const all = buttons(document.body).filter((e) => !leaves(e) && !isOff(e) && !e.matches('[role=tab],[aria-pressed],[aria-expanded]') && START.test(said(e)))
  const verb = (e: HTMLElement) => norm(said(e)).split(' ').slice(0, 2).join(' ')
  for (const e of all) {
    const alike = all.filter((o) => {
      if (o === e || !together(e, o)) return false
      const [a, b] = [e, o].map((x) => x.getBoundingClientRect())
      return (/ (up|with|from|as|by|in)$/.test(verb(e)) && verb(o) === verb(e)) || (a.height > 56 && Math.abs(a.height - b.height) < 24 && o.className === e.className && o.tagName === 'BUTTON')
    })
    const set = uniq([e, ...alike])
    if (set.length > 1 && set.length < 5) return set.slice(0, 3)
  }
  return []
}
// Siblings of one shape, two to four of them, each with words of its own.
function ways(scope: HTMLElement) {
  const all = [...scope.querySelectorAll<HTMLElement>('button,[role=button],[role=radio],a[href]')].filter((e) => visible(e) && !isOff(e) && said(e).length > 3 && !OFF.test(said(e)))
  const by = new Map<Element | null, HTMLElement[]>()
  for (const e of all) by.set(e.parentElement, [...(by.get(e.parentElement) ?? []), e])
  return [...by.values()].find((l) => l.length >= 2 && l.length <= 4 && l.every((e) => e.className === l[0].className && e.getBoundingClientRect().height > 40)) ?? []
}

// One of a list of things to open (a task whose title starts with "Review"), not a job.
function listed(e: HTMLElement) {
  const same = [...document.querySelectorAll<HTMLElement>(e.tagName)].filter((o) => o.className === e.className && visible(o))
  return said(e).split(' ').length > 3 && new Set(same.map(said)).size > 2
}

// ---- Which jobs a screen has -------------------------------------------------------------------
type Job = { spec: Do; label: string; score: number }
function jobs(): Job[] {
  const out: Job[] = []
  const one = sameQuestion()
  for (const e of buttons(document.body)) {
    const label = said(e)
    if (!label || (isOff(e) && !blanks(document.body).length) || DULL.test(label) || OFF.test(label)) continue
    if (e.matches('[role=tab],[aria-pressed],[aria-expanded=true]')) continue
    if (listed(e)) continue
    const starts = START.test(label)
    const full = solid(e)
    const answers = short(e) && buttons(document.body).some((o) => o !== e && short(o) && ANSWERS.some(([yes, no]) => yes.test(label) && no.test(said(o))) && together(e, o))
    const ways = one.includes(e)
    if (one.length && one[0] !== e && ways) continue
    if (!starts && !full && !answers) continue
    if (e.matches('a[href]') && !starts) continue
    if (ANSWERS.some(([, no]) => no.test(label)) && !full) continue
    const spec = specOf(e)
    if (!spec || out.some((j) => norm(j.label) === norm(label))) continue
    out.push({ spec, label, score: (answers || ways ? 6 : 0) + (full ? 3 : 0) + (starts ? 2 : 0) })
  }
  return out.sort((a, b) => b.score - a.score).slice(0, 4)
}

const VERB: [RegExp, string][] = [
  [/^new\s+(.+)/i, 'Create a $1'],
  [/^add\s+(?!to\b)(?:a |an |new )?(.+)/i, 'Add a $1'],
]
// "Add a address" is "Add an address", and "Add a 5 leads" is "Add 5 leads".
const an = (s: string) => (/ a (your|my|our|this|these|all)\b/i.test(s) || /[^su]s$/i.test(s) || /\ba \d/.test(s) ? s.replace(/ a /, ' ') : s.replace(/\ba (?!user|unit|one|uni)([aeiou])/i, 'an $1'))
// `picked`: what was chosen first in what the label opened ("Move to" › "Archive").
function flowName(label: string, screen: Screen, split: Walk['splits'][number] | undefined, title: string, picked: string) {
  const thing = screen.name.replace(/ (detail|page)$/i, '')
  // On the page of one record the job is done to that record; anywhere else, it is done there.
  // "Approve or reject a request" reads well; "Yes or no an article" and "Accept paying or decline a customer" do not.
  const there = (what: string) => (/:\w+\??$/.test(screen.route) && !/s$/.test(thing) && /^(?!yes\b|no\b)\w+( or \w+)?$/i.test(what) ? an(`${what} a ${thing.toLowerCase()}`) : `${what} in ${thing}`)
  const both = split ? `${split.first} or ${split.rivals[0].label.charAt(0).toLowerCase()}${split.rivals[0].label.slice(1)}` : ''
  if (split && split.at === 0 && /which way\?$/i.test(split.question)) return both.length < 48 ? both : split.first
  if (split && split.at === 0) return there(split.question.replace(/\?$/, ''))
  // "New" says less than the "New milestone" picked in its menu.
  const low = (/^(new|add|create)$/i.test(label) && picked.length > label.length && picked.length < 28 && VERB.some(([re]) => re.test(picked)) ? picked : label).replace(/\s+/g, ' ')
  for (const [re, to] of VERB) if (re.test(low)) return an(low.replace(re, to)).replace(/^(\w)/, (c) => c.toUpperCase()).replace(/ ([A-Z][a-z]+)\b/g, (m) => m.toLowerCase())
  if (/\b(to|from|with|in|as|by)$/i.test(low) && picked && picked.length < 28) return `${low} ${picked.charAt(0).toLowerCase()}${picked.slice(1)}`
  if (/^\w+$/.test(low)) return title && title.length > low.length && title.length < 40 ? title : there(/^(new|add)$/i.test(low) ? 'Create' : low)
  return low.charAt(0).toUpperCase() + low.slice(1)
}

// ---- All of it -----------------------------------------------------------------------------------
export async function foundFlows(env: Env, site: Site, deadline: number, keep: (key: string, s: Snap) => void): Promise<Flow[]> {
  const found: { flow: Flow; score: number }[] = []
  const done = new Set<string>()
  const by = new Map(site.screens.map((s) => [s.id, s]))
  const time = () => performance.now() < deadline
  // The app's main screens first, then what is under them.
  const order = [...site.screens].filter((s) => !s.problem).sort((a, b) => Number(b.linked) - Number(a.linked) || depth(a, by, site.home) - depth(b, by, site.home))

  for (const screen of order) {
    if (!time()) break
    let world = await open(env, screen.path).catch(() => null)
    if (!world) continue
    if (site.at(world.route()) !== screen.id) {
      world.end()
      continue
    }
    const list = jobs()
    world.end()
    for (const job of list) {
      if (!time()) break
      const key = norm(job.label)
      if (done.has(key) || done.has(`${screen.id}|${key}`)) continue
      done.add(key)
      const made = await one(env, site, screen, job, time)
      if (!made) continue
      // "Edit Anita" and "Edit Vikram" are one flow: what is done and what comes of it are the same.
      const way = JSON.stringify([screen.id, made.flow.steps.slice(1).map((s) => s.name)])
      if (made.flow.steps.length > 2 && done.has(way)) continue
      done.add(way)
      let id = made.flow.id
      while (found.some((f) => f.flow.id === id)) id += '-2'
      made.flow.id = id
      if (found.some((f) => f.flow.name === made.flow.name)) made.flow.name += ` (${screen.name})`
      for (const k of made.flow.forks) if (!k.after) k.paths.forEach((p) => done.add(`${screen.id}|${norm(p.label)}`))
      for (const s of made.flow.steps) if (s.label) done.add(`${s.screen}|${norm(s.label)}`)
      made.flow.steps.forEach((s, i, all) => i && s.label && done.add(`${all[i - 1].screen}|${norm(s.label)}`))
      made.snaps.forEach((s, i) => s && keep(stepKey(id, i), s))
      found.push({ flow: made.flow, score: made.score })
    }
  }
  // "Send invite" is the end of "Invite a leader", which starts a screen earlier: the longer one says it all.
  const trail = (f: Flow) => f.steps.slice(0, f.main).map((s) => `${s.screen}|${s.label}`)
  const part = (f: Flow) => {
    const own = trail(f).slice(1).join('\n')
    return !f.forks.length && found.some((o) => o.flow !== f && o.flow.main > f.main && trail(o.flow).join('\n').endsWith(`\n${own}`))
  }
  return found
    .filter((f) => !part(f.flow))
    .sort((a, b) => b.score - a.score)
    .slice(0, MOST)
    .map((f) => f.flow)
}

const depth = (s: Screen, by: Map<string, Screen>, home: string) => {
  let n = 0
  for (let at: Screen | undefined = s; at && at.id !== home && n < 9; at = by.get(at.parent)) n++
  return n
}

async function one(env: Env, site: Site, screen: Screen, job: Job, time: () => boolean) {
  const run = async (first: Do[], label: string, start: number): Promise<(Walk & { ok: boolean }) | null> => {
    const world = await open(env, screen.path).catch(() => null)
    if (!world) return null
    const w = new Walker(env, site, world, time)
    try {
      await w.take(`Opens ${screen.name}`, [], '')
      // What came before the way that is being tried, not kept.
      for (const a of first.slice(0, -1)) await w.do(a)
      w.aimed = null
      w.splits = []
      if (first.length > 1) w.seen = [w.seen[0]]
      if (start === 0) {
        const { on, rivals, question } = w.next()
        const mine = rivals.length && on && norm(said(on)) === norm(job.label)
        if (mine) w.splits.push({ at: 0, question, first: job.label, rivals: rivals.map((e) => ({ spec: specOf(e)!, label: said(e) })).filter((r) => r.spec) })
      }
      // A form's own button: the form comes before it.
      if (!layer() && unfilled(document.body) > 1 && ON.test(label)) {
        const filled = await w.fill(() => find('click' in job.spec ? job.spec.click : '') ?? undefined)
        if (filled.length) await w.take(fillName(filled), filled, 'Fill in')
      }
      if (!(await w.press(first[first.length - 1], label))) return { seen: w.seen, end: 'stuck', splits: w.splits, ok: false }
      const end = await w.go(STEPS - start)
      return { seen: w.seen, end, splits: w.splits, ok: true }
    } catch (e) {
      return { seen: w.seen, end: 'stuck', splits: w.splits, ok: w.seen.length > 1 }
    } finally {
      world.end()
    }
  }

  const main = await run([job.spec], job.label, 0)
  // Cut short is not a flow.
  if (!time() || !main?.ok || main.seen.length < 2) return null
  while (main.end === 'stuck' && main.seen.length > 2 && main.seen[main.seen.length - 1].label === 'Fill in') main.seen.pop()
  main.splits = main.splits.filter((x) => x.at < main.seen.length - 1)
  const steps = [...main.seen]
  const forks: Fork[] = []
  // One split to a place, and each of its other ways in a run of its own.
  for (const s of main.splits) {
    if (!time() || forks.length >= 2) break
    const before = steps.slice(1, s.at + 1).flatMap((x) => x.do)
    const paths: Fork['paths'] = []
    for (const r of s.rivals) {
      const other = await run([...before, r.spec], r.label, s.at + 1)
      if (!time() || !other?.ok || other.seen.length < 2) continue
      const own = other.seen.slice(1)
      // The same picture as the first way is no other way.
      if (own[own.length - 1].snap.html === steps[Math.min(s.at + own.length, main.seen.length - 1)]?.snap.html) continue
      // Its place is on the first way's picture only when the page was scrolled alike.
      if (own[0].moved !== !!main.seen[s.at + 1]?.moved) own[0].at = undefined
      paths.push({ label: r.label, from: steps.length, count: own.length })
      steps.push(...own)
    }
    if (paths.length) forks.push({ after: s.at, question: s.question, first: s.first, paths })
  }
  const moved = main.seen.some((s) => s.overlay || s.toast) || main.seen.length > 2
  if (!moved && !forks.length) return null
  if (main.end === 'stuck' && main.seen.length < 3 && !forks.length) return null
  if (main.end === 'refused' && !forks.length) return null
  const last = main.seen[main.seen.length - 1]
  const title = main.seen.find((s) => s.overlay)?.name ?? ''
  const picked = main.seen[main.seen.findIndex((s) => s.overlay) + 1]?.label ?? ''
  const name = flowName(job.label, screen, main.splits.find((s) => forks.some((f) => f.after === s.at)), title, picked === 'Fill in' ? '' : picked)
  const flow: Flow = {
    id: name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'flow',
    name,
    goal: '',
    role: '',
    source: 'found',
    steps: steps.map((s): Step => ({ name: s.name, screen: s.screen, path: s.path, label: s.label, do: s.do, ...(s.overlay ? { overlay: true } : {}), ...(s.at ? { at: s.at } : {}) })),
    main: main.seen.length,
    forks,
  }
  const score = (forks.length ? 6 : 0) + (last.toast ? 4 : 0) + (main.end === 'done' ? 3 : main.end === 'refused' ? -6 : 0) + Math.min(4, main.seen.length) + job.score / 3
  return { flow, snaps: steps.map((s) => s.snap), score }
}
export { CONTROL }
