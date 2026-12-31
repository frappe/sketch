// The page as it is now, as a still copy: its HTML with what lives outside the HTML (typed words, ticks, drawings, scroll)
// written in. And one sheet for all copies: the rules any of them uses, as they apply at the size recorded.
import type { Snap } from './types'
import { frames, scriptFonts, sleep, type Env } from './worlds'

const SKIP = new Set(['SCRIPT', 'STYLE', 'LINK', 'NOSCRIPT', 'TEMPLATE'])
// On what is an option's own in a still.
export const OWN = 'data-map-own'
export const SIZE = () => ({ w: window.innerWidth, h: window.innerHeight })

// Viewport units mean the recorded page, wherever the copy is shown.
const units = (css: string) =>
  css.replace(/(?<![\w#-])(-?\d*\.?\d+)([dsl]?v(?:h|w|min|max))\b/g, (_, n, u) => {
    const { w, h } = SIZE()
    const of = u.endsWith('min') ? Math.min(w, h) : u.endsWith('max') ? Math.max(w, h) : u.endsWith('h') ? h : w
    return `${Math.round(n * of) / 100}px`
  })

function drawing(c: HTMLCanvasElement) {
  try {
    return c.width && c.height ? c.toDataURL('image/webp', 0.7) : ''
  } catch {
    return ''
  }
}

// A still is kept as XHTML, not HTML: the tree Vue builds may hold what the HTML parser would pull apart (a link inside a
// link, a <div> inside a <p>, a row outside its table), and XHTML gives back the tree that was there.
const NOT_XML = /[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]|[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g
const NAME = /^[A-Za-z_][\w.-]*$/
export const parse = (html: string) => {
  const root = new DOMParser().parseFromString(html, 'application/xhtml+xml').documentElement
  return root.querySelector('parsererror') ? null : root
}

export function capture(): Snap {
  const scroll: Snap['scroll'] = []
  let n = 0
  const copy = (from: Element): Element | null => {
    if (SKIP.has(from.tagName)) return null
    // Closed, but still on its way out.
    if (from.getAttribute('data-removed') === 'true' && from.hasAttribute('data-sonner-toast')) return null
    if (/^(dialog|alertdialog|menu|listbox)$/.test(from.getAttribute('role') ?? '') && from.getAttribute('data-state') === 'closed') return null
    if (from.tagName === 'CANVAS' || from.tagName === 'IFRAME' || from.tagName === 'VIDEO') {
      const box = document.createElement(from.tagName === 'CANVAS' ? 'img' : 'div')
      for (const a of from.attributes) if (a.name === 'class' || a.name === 'style' || a.name === OWN) box.setAttribute(a.name, a.value)
      if (from.tagName === 'CANVAS') box.setAttribute('src', drawing(from as HTMLCanvasElement) || 'data:,')
      const r = from.getBoundingClientRect()
      ;(box as HTMLElement).style.width = `${(from as HTMLElement).offsetWidth || r.width}px`
      ;(box as HTMLElement).style.height = `${(from as HTMLElement).offsetHeight || r.height}px`
      n++
      return box
    }
    const to = from.cloneNode(false) as Element
    for (const a of [...to.attributes])
      if (/^on/i.test(a.name) || a.name === 'autofocus' || a.name === 'srcdoc' || !(a.namespaceURI || NAME.test(a.name))) to.removeAttribute(a.name)
      else if (a.value.search(NOT_XML) >= 0) a.value = a.value.replace(NOT_XML, '')
    const css = to.getAttribute('style')
    if (css && /\dv|\d[dsl]v/.test(css)) to.setAttribute('style', units(css))
    const at = n++
    if (from.scrollTop || from.scrollLeft) scroll.push([at, Math.round(from.scrollTop), Math.round(from.scrollLeft)])
    if (from instanceof HTMLInputElement) {
      // A password shows as dots, and only how many of them is kept.
      if (from.type === 'password') to.setAttribute('value', '•'.repeat(from.value.length))
      else if (from.type !== 'file') to.setAttribute('value', from.value.replace(NOT_XML, ''))
      if (from.checked) to.setAttribute('checked', '')
      else to.removeAttribute('checked')
    } else if (from instanceof HTMLTextAreaElement) {
      to.textContent = from.value.replace(NOT_XML, '')
      return to
    } else if (from instanceof HTMLOptionElement) to.toggleAttribute('selected', from.selected)
    for (const kid of from.childNodes) {
      if (kid.nodeType === 3) to.append((kid.nodeValue ?? '').replace(NOT_XML, ''))
      else if (kid.nodeType === 1) {
        const k = copy(kid as Element)
        if (k) to.append(k)
      }
    }
    return to
  }
  const page = document.scrollingElement
  const top = page ? [Math.round(page.scrollTop), Math.round(page.scrollLeft)] : [0, 0]
  const all = document.createElement('div')
  for (const e of document.body.children) {
    const c = copy(e)
    if (c) all.append(c)
  }
  const html = new XMLSerializer().serializeToString(all)
  if (top[0] || top[1]) scroll.unshift([-1, top[0], top[1]])
  return { html, scroll }
}

// Most pages turn dark by their styles alone, and one copy does for both themes. A page whose script picks its colours, or
// that has a chart, is turned dark for a moment and copied again.
const THEMED = /useColorScheme|useResolvedColorScheme|data-theme|dataset\.theme/
export const readsTheme = (files: Record<string, string>) => Object.entries(files).some(([file, text]) => /\.(vue|ts|js)$/.test(file) && THEMED.test(text))
const CHART = 'canvas,[_echarts_instance_]'
// What is there with the page dark for a moment.
export async function inDark<T>(env: Env, look: () => T, turned: () => Promise<unknown> = () => sleep(0)): Promise<T> {
  const was = env.scheme()
  env.paint('dark')
  await turned()
  const seen = look()
  env.paint(was)
  await turned()
  return seen
}
export async function still(env: Env): Promise<Snap> {
  if (env.world) env.saw?.(env.world)
  const snap = capture()
  const chart = document.querySelector(CHART)
  if (!env.themed && !(chart && env.themed !== null)) return snap
  const dark = await inDark(env, () => capture().html, () => (chart ? frames(3) : sleep(0)))
  if (dark !== snap.html) snap.dark = dark
  return snap
}

// ---- The sheet
const LIVE = /:(hover|focus|focus-visible|focus-within|active|visited|target)\b/
const PSEUDO = /::?(before|after|placeholder|marker|selection|first-line|first-letter|backdrop|file-selector-button|-webkit-[\w-]+|-moz-[\w-]+)(\([^)]*\))?/g
const STATE = /:(disabled|enabled|checked|indeterminate|placeholder-shown|autofill|open|read-only|required|invalid|valid|host|-moz-[\w-]+|-webkit-[\w-]+)\b(\([^)]*\))?/g

function split(s: string) {
  const out: string[] = []
  let deep = 0
  let cur = ''
  for (let i = 0; i < s.length; i++) {
    const c = s[i]
    if (c === '\\') {
      cur += c + s[++i]
      continue
    }
    if (c === '(' || c === '[') deep++
    if (c === ')' || c === ']') deep--
    if (c === ',' && !deep) {
      out.push(cur.trim())
      cur = ''
    } else cur += c
  }
  out.push(cur.trim())
  return out
}

// A still is drawn in a shadow root, in one box that stands for both <html> and <body>.
const boxed = (sel: string) =>
  sel
    .replace(/^html\b((?:[.:[][^\s>+~]*)?)\s*>?\s*body\b/, ':where(.still$1)')
    .replace(/^(?:html|body)(?![\w-])/, ':where(.still)')
    .replace(/:root\b/g, '.still')
// The class words of the page itself, for that box.
export const pageClass = () => [...new Set([...document.documentElement.classList, ...document.body.classList, 'still'])].join(' ')
const absolute = (css: string, from: string | null) =>
  units(css).replace(/url\((['"]?)(?!data:|blob:|https?:|\/|#)([^'")]+)\1\)/g, (_, q, u) => {
    const at = new URL(u, from ?? location.href)
    return `url(${q}${at.pathname}${at.search}${q})`
  })

// The rules of every sheet of the page, with the address its own urls start from. A Prototype's page has an origin of its
// own, so the rules of a linked sheet cannot be read off it: its text is fetched, which the Runtime's files allow.
type Sheet = { rules: CSSRuleList; from: string | null }
async function rulesOf(s: CSSStyleSheet): Promise<Sheet | null> {
  try {
    return { rules: s.cssRules, from: s.href }
  } catch {
    const from = s.href!
    const text = await fetch(from).then((r) => (r.ok ? r.text() : null), () => null)
    if (text === null) {
      // Without the Runtime's own styles there is no picture. A sheet the Prototype links from elsewhere may be out of reach.
      if (new URL(from).origin === new URL(location.href).origin) throw new Error(`The styles at ${from} could not be read.`)
      return null
    }
    const own = new CSSStyleSheet()
    own.replaceSync(text)
    return { rules: own.cssRules, from }
  }
}
const sheets = async () => {
  const all = [...document.styleSheets].filter((s) => (s.ownerNode as Element | null)?.id !== 'record-still')
  return (await Promise.all(all.map(rulesOf))).filter((s) => !!s)
}

export async function sheet(snaps: Snap[]): Promise<{ css: string; fonts: string }> {
  const doc = document.implementation.createHTMLDocument('')
  doc.documentElement.setAttribute('data-theme', 'dark')
  const seen = new Set<string>()
  for (const html of snaps.flatMap((s) => [s.html, s.dark])) {
    if (!html || seen.has(html)) continue
    seen.add(html)
    const root = parse(html)
    if (root) doc.body.append(doc.importNode(root, true))
  }
  const memo = new Map<string, boolean>()
  const used = (sel: string) => {
    if (LIVE.test(sel.replace(/\\./g, ''))) return false
    if (/^(\*|html|:root|body|::backdrop)/.test(sel)) return true
    let q = sel.replace(PSEUDO, '').replace(STATE, '').trim()
    if (!q || /[>+~\s]$/.test(q)) q += '*'
    let hit = memo.get(q)
    if (hit === undefined) {
      try {
        hit = !!doc.querySelector(q)
      } catch {
        hit = true
      }
      memo.set(q, hit)
    }
    return hit
  }
  const fonts: string[] = []
  const walk = (rules: CSSRuleList, from: string | null): string => {
    let css = ''
    for (const r of rules) {
      if (r instanceof CSSFontFaceRule) fonts.push(absolute(r.cssText, from))
      else if (r instanceof CSSKeyframesRule) continue
      else if (r instanceof CSSMediaRule) {
        if (matchMedia(r.conditionText).matches && !/hover|pointer|print/.test(r.conditionText)) css += walk(r.cssRules, from)
      } else if (r instanceof CSSSupportsRule) {
        if (CSS.supports(r.conditionText)) css += walk(r.cssRules, from)
      } else if (r instanceof CSSStyleRule) {
        const keep = split(r.selectorText).filter(used)
        const inner = r.cssRules?.length ? walk(r.cssRules, from) : ''
        if (keep.length && (r.style.length || inner)) css += `${keep.map(boxed).join(',')}{${absolute(r.style.cssText, from)}${inner}}\n`
      } else if ('cssRules' in r) {
        const inner = walk((r as CSSGroupingRule).cssRules, from)
        if (inner) css += `${r.cssText.slice(0, r.cssText.indexOf('{')).trim()}{${inner}}\n`
      }
    }
    return css
  }
  let css = ''
  for (const s of await sheets()) css += walk(s.rules, s.from)
  return { css, fonts: [...new Set([...fonts, ...scriptFonts])].join('\n') }
}
