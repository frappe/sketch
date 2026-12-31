// The recorder's hands: it finds a control the way a person does, by the words on it, and presses, types and picks as
// they would. A step that cannot be done says why in words the prototype's agent can act on.
import { frames, sleep, type World } from './worlds'
import type { Do } from './types'

export class StepError extends Error {}

export const norm = (s: string) => s.replace(/\s+/g, ' ').trim().toLowerCase()
export const visible = (e: Element) => {
  const r = e.getBoundingClientRect()
  if (!r.width || !r.height) return false
  const cs = getComputedStyle(e)
  return cs.visibility !== 'hidden' && cs.display !== 'none'
}
const POPUPS = '[role=dialog],[role=alertdialog],[role=listbox],[role=menu]'
export const popups = () => [...document.querySelectorAll<HTMLElement>(POPUPS)].filter((e) => visible(e) && e.dataset.state !== 'closed')
// The layer on top, when one is open: a person cannot reach what is under it. A dialog is over the page wherever it is
// in the document; a list that is part of a page (an open listbox with nothing round it) is not a layer.
export function layer(): HTMLElement | null {
  const open = popups().filter((e) => e.matches('[role=dialog],[role=alertdialog]') || e.closest('[data-reka-popper-content-wrapper],[data-side]'))
  return open.pop() ?? null
}
export const CONTROL =
  'button,a[href],input,textarea,select,summary,[role=button],[role=link],[role=menuitem],[role=menuitemradio],[role=menuitemcheckbox],[role=option],[role=tab],[role=combobox],[role=checkbox],[role=switch],[role=radio],label'
const POINTER = 'tr,li,[role=row],[role=listitem],div,span,article,section,td'
export const words = (e: Element) =>
  ((e as HTMLElement).innerText || (e as HTMLInputElement).value || e.getAttribute('aria-label') || (e as HTMLInputElement).placeholder || e.getAttribute('title') || '').replace(/\s+/g, ' ').trim()
export const isOff = (e: Element) => (e as HTMLButtonElement).disabled || e.getAttribute('aria-disabled') === 'true' || e.hasAttribute('data-disabled')

// `=Save` is the whole text; anything else is a part of it. `css:` and `role:` name a control with no words.
export function find(spec: string, nth = 0): HTMLElement | null {
  const top = layer()
  const scopes: ParentNode[] = top ? [top, document.body] : [document.body]
  const raw = spec.startsWith('css:') ? spec.slice(4) : spec.startsWith('role:') ? `[role=${spec.slice(5)}]` : ''
  if (raw) {
    for (const s of scopes) {
      const hit = [...s.querySelectorAll<HTMLElement>(raw)].filter(visible)[nth]
      if (hit) return hit
    }
    return null
  }
  const exact = spec.startsWith('=')
  const want = norm(exact ? spec.slice(1) : spec)
  if (!want) return null
  const says = (e: Element, whole: boolean) => {
    const t = norm(words(e))
    const l = norm(e.getAttribute('aria-label') ?? '')
    return whole ? t === want || l === want : t.includes(want) || l.includes(want)
  }
  // The smallest match is the control, not the card around it.
  const inmost = (list: HTMLElement[]) => list.filter((e) => !list.some((o) => o !== e && e.contains(o)))
  for (const s of scopes) {
    const controls = [...s.querySelectorAll<HTMLElement>(CONTROL)].filter(visible)
    const whole = inmost(controls.filter((e) => says(e, true)))
    if (whole[nth]) return whole[nth]
    if (exact) continue
    const part = inmost(controls.filter((e) => says(e, false)))
    if (part[nth]) return part[nth]
    // A row or a card with a click on it, which says nothing of being a control.
    const pointer = inmost([...s.querySelectorAll<HTMLElement>(POINTER)].filter((e) => visible(e) && getComputedStyle(e).cursor === 'pointer' && says(e, false)))
    if (pointer[nth]) return pointer[nth]
  }
  return null
}

// Looked for until it is there, a moment: what opens it may still be on its way.
async function until<T>(look: () => T | null | undefined, ms = 1500): Promise<T | null> {
  const end = performance.now() + ms
  for (;;) {
    const hit = look()
    if (hit) return hit
    if (performance.now() > end) return null
    await frames(2)
  }
}

// The part of it that shows: what it is scrolled in, and the page, cut it off.
export function shown(e: HTMLElement) {
  const r = e.getBoundingClientRect()
  let [x0, y0, x1, y1] = [Math.max(0, r.left), Math.max(0, r.top), Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)]
  for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
    const c = getComputedStyle(a)
    if (!/auto|scroll|hidden|clip/.test(c.overflowX + c.overflowY)) continue
    const b = a.getBoundingClientRect()
    ;[x0, y0, x1, y1] = [Math.max(x0, b.left), Math.max(y0, b.top), Math.min(x1, b.right), Math.min(y1, b.bottom)]
  }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0, cut: x1 - x0 < Math.min(r.width, innerWidth / 2) * 0.9 || y1 - y0 < Math.min(r.height, innerHeight / 2) * 0.9 }
}

export function press(e: HTMLElement) {
  // Only when it is out of sight: a person does not scroll to a button they see.
  if (shown(e).cut) e.scrollIntoView({ block: 'center', inline: 'nearest' })
  const r = e.getBoundingClientRect()
  const o = { bubbles: true, cancelable: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, view: window }
  // A menu's options are picked on a mouse's release, which a made-up event does not count as; a finger's tap is taken.
  const tap = /^(option|menuitem|menuitemradio|menuitemcheckbox)$/.test(e.getAttribute('role') ?? '')
  const p = { ...o, pointerId: 1, pointerType: tap ? 'touch' : 'mouse', isPrimary: true }
  e.dispatchEvent(new PointerEvent('pointerover', p))
  e.dispatchEvent(new PointerEvent('pointermove', p))
  e.dispatchEvent(new MouseEvent('mouseenter', o))
  e.dispatchEvent(new PointerEvent('pointerdown', { ...p, buttons: 1 }))
  e.dispatchEvent(new MouseEvent('mousedown', { ...o, buttons: 1 }))
  const focus = (e.closest('button,a,input,textarea,select,[tabindex],[contenteditable]') as HTMLElement | null) ?? null
  if (focus) focus.focus({ preventScroll: true })
  else (document.activeElement as HTMLElement | null)?.blur?.()
  e.dispatchEvent(new PointerEvent('pointerup', p))
  e.dispatchEvent(new MouseEvent('mouseup', o))
  if (e.isConnected) e.click()
}

const TEXTY = 'input:not([type=checkbox]):not([type=radio]):not([type=file]):not([type=hidden]):not([type=range]):not([type=color]),textarea'
export const textFields = (scope: ParentNode) => [...scope.querySelectorAll<HTMLInputElement>(TEXTY)].filter((f) => visible(f) && !f.disabled && !f.readOnly)
export const labelOf = (f: HTMLInputElement) =>
  words(f.labels?.[0] ?? document.createElement('i')) || f.getAttribute('aria-label') || f.placeholder || f.name || ''
const bare = (t: string) => norm(t).replace(/\s*\*?\s*\(required\)\s*$/, '').replace(/\s*\*$/, '').trim()

export function fieldNow(into: string, nth: number): HTMLInputElement | null {
  const want = bare(into)
  const top = layer() ?? document.body
  const all = textFields(top)
  const names = (f: HTMLInputElement) => [labelOf(f), f.placeholder, f.getAttribute('aria-label') ?? ''].map(bare)
  const whole = all.filter((f) => names(f).includes(want))
  if (whole[nth]) return whole[nth]
  const part = all.filter((f) => names(f).some((n) => n.includes(want)))
  if (part[nth]) return part[nth]
  // Words above a field that no label ties to it.
  const said = [...top.querySelectorAll<HTMLElement>('label,span,p,div')].filter((n) => visible(n) && !n.querySelector('label,span,p,div') && bare(n.innerText) === want)
  for (const n of said) {
    const after = all.filter((f) => n.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING)
    if (after[nth]) return after[nth]
  }
  return null
}

export function setValue(f: HTMLInputElement | HTMLTextAreaElement, text: string) {
  const proto = f.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype
  Object.getOwnPropertyDescriptor(proto, 'value')!.set!.call(f, text)
  f.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }))
  f.dispatchEvent(new Event('change', { bubbles: true }))
}
const typed = (f: HTMLInputElement, text: string) => {
  press(f)
  const last = text.slice(-1)
  f.dispatchEvent(new KeyboardEvent('keydown', { key: last, bubbles: true }))
  setValue(f, text)
  f.dispatchEvent(new KeyboardEvent('keyup', { key: last, bubbles: true }))
}

async function write(text: string, nth: number) {
  const top = layer() ?? document.body
  const ed = [...top.querySelectorAll<HTMLElement>('[contenteditable=true],[contenteditable=""]')].filter(visible)[nth]
  if (!ed) throw new StepError('there is no text editor to write in')
  press(ed)
  ed.focus()
  const at = document.createRange()
  at.selectNodeContents(ed)
  at.collapse(false)
  getSelection()!.removeAllRanges()
  getSelection()!.addRange(at)
  text.split('\n').forEach((line, i) => {
    if (i) document.execCommand('insertParagraph')
    document.execCommand('insertText', false, line)
  })
  await frames(2)
}

// The smallest picture there is, or a few words: enough for the page to show that a file was added.
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
function sample(accept: string) {
  if (!accept || /image|png|jpe?g/i.test(accept)) return new File([Uint8Array.from(atob(PNG), (c) => c.charCodeAt(0))], 'sample.png', { type: 'image/png' })
  if (/csv|sheet|excel|xls/i.test(accept)) return new File(['Name,Email\nAsha Rao,asha@example.com\n'], 'sample.csv', { type: 'text/csv' })
  return new File(['%PDF-1.4\n%%EOF'], 'sample.pdf', { type: 'application/pdf' })
}
async function upload(near: string, nth: number) {
  const top = layer() ?? document.body
  const inside = [...top.querySelectorAll<HTMLInputElement>('input[type=file]')]
  const pool = inside.length ? inside : [...document.querySelectorAll<HTMLInputElement>('input[type=file]')]
  const want = norm(near)
  // The input whose own row (the nearest block around it with no other file input) says the words.
  const owns = (i: HTMLInputElement) => {
    for (let a = i.parentElement, n = 0; a && n < 8 && a.querySelectorAll('input[type=file]').length === 1; a = a.parentElement, n++) if (norm(a.innerText).includes(want)) return true
    return false
  }
  const input = (want && pool.filter(owns)[nth]) || pool[nth]
  if (!input) throw new StepError(`there is no file input${near ? ` near "${near}"` : ''}`)
  const dt = new DataTransfer()
  dt.items.add(sample(input.accept))
  input.files = dt.files
  input.dispatchEvent(new Event('input', { bubbles: true }))
  input.dispatchEvent(new Event('change', { bubbles: true }))
}

// The select, date or combobox under a label.
export function openerNow(label: string, nth: number): HTMLElement | null {
  const want = bare(label)
  const top = layer() ?? document.body
  const all = [...top.querySelectorAll<HTMLElement>('[role=combobox],button[aria-haspopup],select')].filter(visible)
  const named = all.filter((e) => bare(e.getAttribute('aria-label') ?? '') === want || bare(words((e as any).labels?.[0] ?? document.createElement('i'))) === want)
  if (named[nth]) return named[nth]
  const said = [...top.querySelectorAll<HTMLElement>('label,span,p,div')].filter((n) => visible(n) && bare(n.innerText) === want && (n.tagName === 'LABEL' || !n.querySelector('label,span,p,div')))
  for (const n of said) {
    const after = all.filter((e) => n.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING)
    if (after[nth]) return after[nth]
  }
  return null
}

export const doList = (d: Do | Do[] | undefined): Do[] => (d ? (Array.isArray(d) ? d : [d]) : [])

// What a person could press instead, for the message of a step that found nothing.
function choices() {
  const top = layer() ?? document.body
  const list = [...new Set([...top.querySelectorAll(CONTROL)].filter(visible).map((e) => words(e).slice(0, 40)).filter(Boolean))]
  return list.length ? ` The ${layer() ? 'open layer' : 'page'} has: ${list.slice(0, 14).join(' · ')}${list.length > 14 ? ' …' : ''}` : ''
}

// Why nothing could be pressed: there are fewer of it, or it is there and is no control.
function noClick(spec: string, nth: number) {
  const want = spec.replace(/^=/, '')
  let n = 0
  while (n < nth && find(spec, n)) n++
  if (n) return `only ${n} to click say${n > 1 ? '' : 's'} "${want}", and nth ${nth} is number ${nth + 1}.`
  if (/^(css|role):/.test(spec)) return `nothing to click is ${want}.${choices()}`
  const top = layer() ?? document.body
  const said = [...top.querySelectorAll<HTMLElement>('*')].filter((e) => visible(e) && norm(e.innerText ?? '').includes(norm(want))).pop()
  if (!said) return `nothing to click says "${want}".${choices()}`
  // `to` on a component that has no such prop ends up as a bare attribute, and the row leads nowhere.
  const dead = said.closest<HTMLElement>('[to]:not(a)')
  const why = dead ? ` It sits in a <${dead.tagName.toLowerCase()} to="${dead.getAttribute('to')}">, which is not a link: that component has no \`to\` prop (ListRow takes \`route\`).` : ''
  const whole = spec.startsWith('=') && find(want) ? ` "${words(find(want)!).slice(0, 40)}" can be, without the = sign.` : ''
  return `"${want}" is there, but it is not something to click.${why}${whole || (why ? '' : choices())}`
}

export async function act(a: Do, { router, did }: World) {
  const nth = ('nth' in a && a.nth) || 0
  if ('go' in a) {
    if (!router.resolve(a.go).matched.length) throw new StepError(`no page has the address ${a.go}`)
    await router.push(a.go)
  } else if ('click' in a) {
    const e = await until(() => find(a.click, nth))
    if (!e) throw new StepError(noClick(a.click, nth))
    for (let i = 0; i < 10 && isOff(e); i++) await frames(2)
    if (isOff(e)) throw new StepError(`"${a.click.replace(/^=/, '')}" is switched off here`)
    press(e)
  } else if ('open' in a) {
    const e = await until(() => openerNow(a.open, nth))
    if (!e) throw new StepError(`no select, date or menu is labelled "${a.open}".${choices()}`)
    press(e)
  } else if ('type' in a) {
    const f = await until(() => fieldNow(a.into, nth))
    if (!f) throw new StepError(`no field is labelled "${a.into}". The fields are: ${textFields(layer() ?? document.body).map(labelOf).filter(Boolean).slice(0, 12).join(' · ') || 'none'}`)
    typed(f, a.type)
  } else if ('write' in a) await write(a.write, nth)
  else if ('upload' in a) await upload(a.upload, nth)
  else if ('press' in a) {
    const t = document.activeElement && document.activeElement !== document.body ? document.activeElement : (layer() ?? document.body)
    t.dispatchEvent(new KeyboardEvent('keydown', { key: a.press, bubbles: true, cancelable: true }))
    t.dispatchEvent(new KeyboardEvent('keyup', { key: a.press, bubbles: true }))
  } else if ('wait' in a) {
    const want = norm(a.wait)
    if (!(await until(() => norm(document.body.innerText).includes(want), 4000))) throw new StepError(`nothing says "${a.wait}"`)
  } else if ('scroll' in a) {
    const boxes = [...document.querySelectorAll<HTMLElement>('body *')].filter((n) => n.scrollHeight > n.clientHeight + 20 && /auto|scroll/.test(getComputedStyle(n).overflowY))
    const box = boxes.sort((x, y) => y.clientHeight * y.clientWidth - x.clientHeight * x.clientWidth)[0]
    if (box) box.scrollTop = a.scroll
    else window.scrollTo(0, a.scroll)
  }
  did.push(a)
  await sleep(0)
}

// The words on the arrow into a step, from what is done to get there.
export function labelFor(list: Do[]): string {
  const last = [...list].reverse().find((a) => 'click' in a || 'press' in a || 'upload' in a || 'write' in a || 'type' in a || 'open' in a || 'go' in a)
  if (!last) return ''
  if ('click' in last) return /^(css|role):/.test(last.click) ? '' : last.click.replace(/^=/, '')
  if ('upload' in last) return 'Add file'
  if ('type' in last || 'write' in last) return 'Fill in'
  if ('open' in last) return last.open
  if ('press' in last) return last.press
  return ''
}
