// The stills themselves, kept next to their pictures: what the Canvas draws where a small picture is not sharp enough. One
// bundle holds the stills of one lot with the sheet they share, compressed together, as they are nearly the same page.
//
// A still is a Prototype's own markup. The reader's browser draws it only in a frame no script runs in, with a CSP that
// lets nothing out (runtime/map/copies.ts), and that is what keeps the reader safe. What acts, leads somewhere or asks for
// something is taken out here as well, as a second layer that promises less: it is said in too many ways to find every one.
import { constants, brotliCompress } from 'node:zlib'
import { promisify } from 'node:util'

// The largest page of all we know is 4.1 MB, with 6,600 elements (forty portraits drawn as SVG).
const MAX_STILL = 8_000_000
const MAX_NODES = 20_000
const MAX_BUNDLE = 16_000_000
// The styles and fonts of the largest page of all we know are 0.3 MB. The reader's browser works them out for every tile.
const MAX_SHEET = 2_000_000
// In base64, as sketch/map_recording.py `MAX_COPIES`.
const MAX_PACKED = 4_000_000
const PICTURE = /^data:(?:image|font|application)\/[^\s"'<>]*$/

// How long a text is with its pictures in it, as it is drawn: a page can name one large picture a million times over, and
// each `&` in one is written as `&amp;` there.
const filled = (text, sizes) => [...text.matchAll(/sketch-pic-(\d+)(?!\d)/g)].reduce((size, [, n]) => size + (sizes[n] ?? 0), text.length)

// One bundle: a line of JSON that says how long each part is, then the parts one after the other (runtime/map/copies.ts
// `read`). `stills` are light and dark: [{ html, scroll }, { html, scroll }?].
export class Bundle {
	#stills = []
	#size
	#sizes
	constructor({ css, fonts, pictures, box }) {
		this.pictures = (pictures ?? []).map((url) => (PICTURE.test(url) ? url : 'data:,'))
		this.sheet = [css ?? '', fonts ?? '', ...this.pictures]
		this.box = box ?? ''
		this.#sizes = this.pictures.map((url) => url.length + 4 * (url.split('&').length - 1))
		// A sheet too large to draw with leaves no room for any still.
		this.#size = filled(this.sheet[0], this.#sizes) + this.sheet[1].length > MAX_SHEET ? MAX_BUNDLE : this.sheet.reduce((n, part) => n + part.length, 0)
	}
	// Its place in the bundle, or -1 when there is no room for it: it has a large picture then (record-lib.mjs `takeLarge`).
	add(themes) {
		const size = themes.reduce((n, still) => n + still.html.length, 0)
		if (this.#size + size > MAX_BUNDLE || themes.some((still) => filled(still.html, this.#sizes) > MAX_STILL)) return -1
		this.#size += size
		return this.#stills.push(themes) - 1
	}
	// In base64, or '' when there is nothing in it or it is too large to keep.
	async pack() {
		if (!this.#stills.length) return ''
		const head = { box: this.box, sheet: this.sheet.map((part) => part.length), stills: this.#stills.map((themes) => themes.map(({ html, scroll }) => ({ length: html.length, scroll }))) }
		const text = [`${JSON.stringify(head)}\n`, ...this.sheet, ...this.#stills.flat().map((still) => still.html)].join('')
		const packed = await promisify(brotliCompress)(text, { params: { [constants.BROTLI_PARAM_QUALITY]: 9, [constants.BROTLI_PARAM_LGWIN]: 24, [constants.BROTLI_PARAM_SIZE_HINT]: text.length } })
		const data = packed.toString('base64')
		return data.length > MAX_PACKED ? '' : data
	}
}

export const LIMITS = { still: MAX_STILL, nodes: MAX_NODES }

// Runs in the easel (record-lib.mjs `setUp`): `__copy` gives a still without what acts, leads somewhere or asks for
// something, and `__sheet` the styles without the last.
export function setUpCopies({ still: most, nodes }) {
	const GONE = new Set('script noscript template iframe frame frameset object embed applet portal link meta base audio video animate animatemotion animatetransform set'.split(' '))
	const LEADS = new Set('action formaction ping target download srcdoc background poster data codebase manifest autofocus loading name'.split(' '))
	// A picture is named by its number (runtime/record/pictures.ts), and a drawn one can go on after it: `sketch-pic-4(%23b)…`.
	const OWN = /^(?:data:image\/|sketch-pic-\d)/i
	// An address in a style is a picture, a part of the page itself or the Runtime's own font, or it is an empty one. The
	// styles are as the browser wrote them down, so what is a string and what an address is plain to see.
	const ASKS_NOTHING = /^(?:data:|sketch-pic-\d|#|\/sketch-runtime\/[\w.-]+\/Inter\.var\.woff2(?:\?v=[\d.]+)?$)/i
	const ADDRESS = /\burl\(\s*(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'|([^)"']*))\s*\)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/gis
	const emptied = (css) =>
		css.replace(ADDRESS, (was, double, single, bare) => {
			const at = double ?? single ?? bare
			return at === undefined || ASKS_NOTHING.test(at.trim()) ? was : 'url("data:,")'
		})
	const rulesOf = (css) => {
		const sheet = new CSSStyleSheet()
		sheet.replaceSync(css ?? '')
		return emptied([...sheet.cssRules].map((r) => r.cssText).join('\n'))
	}
	window.__sheet = ({ css, fonts }) => ({ css: rulesOf(css), fonts: rulesOf(fonts) })
	const tidy = (e) => {
		if (e.localName === 'style') e.textContent = rulesOf(e.textContent)
		const css = e.style?.cssText ?? ''
		if (emptied(css) !== css) e.setAttribute('style', emptied(css))
		for (const a of [...e.attributes]) {
			const name = a.localName.toLowerCase()
			if (name.startsWith('on') || LEADS.has(name)) e.removeAttributeNode(a)
			// A link looks like one by having an address.
			else if (name === 'href' && !a.value.startsWith('#') && !OWN.test(a.value)) a.value = '#'
			// Nothing outside is reached from here either, so its place is as empty as on the picture.
			else if ((name === 'src' || name === 'srcset') && !OWN.test(a.value)) a.value = 'data:,'
			// `fill` and `mask` of a drawing are styles too.
			else if (name !== 'style' && e.namespaceURI === 'http://www.w3.org/2000/svg') a.value = emptied(a.value)
		}
	}
	// Cleans a page, and gives the elements that are left.
	const cleaned = (root) => {
		for (const e of root.querySelectorAll('*')) if (GONE.has(e.localName.toLowerCase())) e.remove()
		const other = root.ownerDocument.createTreeWalker(root, NodeFilter.SHOW_COMMENT | NodeFilter.SHOW_PROCESSING_INSTRUCTION)
		const notes = []
		while (other.nextNode()) notes.push(other.currentNode)
		notes.forEach((n) => n.remove())
		const left = [...root.querySelectorAll('*')]
		if (left.length <= nodes) left.forEach(tidy)
		return left
	}
	// A frame reads it as HTML, where some elements may not hold others and are closed early. Scripts put them there all the
	// same, so those get a name that may, and look as they did: the styles of a page are on its classes.
	const CLOSED = [
		[`p:has(${'address article aside blockquote details dialog div dl dd dt fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr li main menu nav ol p pre section summary table ul'.split(' ').join()})`, 'div'],
		['button button, form form', 'div'],
		['a a', 'span'],
	]
	const renamed = (e, name) => {
		const other = e.ownerDocument.createElementNS(e.namespaceURI, name)
		for (const a of [...e.attributes]) other.setAttributeNodeNS(e.removeAttributeNode(a))
		other.append(...e.childNodes)
		e.replaceWith(other)
		return other
	}
	const shape = (root) => [...root.querySelectorAll('*')].map((e) => `${e.localName} ${e.parentElement === root ? '' : e.parentElement.localName}`).join()
	window.__copy = ({ html, scroll }) => {
		const page = new DOMParser().parseFromString(html, 'application/xhtml+xml')
		const root = page.documentElement
		if (page.querySelector('parsererror')) return null
		const scrolled = new Map()
		const all = [...root.querySelectorAll('*')]
		for (const [i, top, left] of scroll) scrolled.set(i < 0 ? root : all[i], [top, left])
		const left = cleaned(root)
		if (left.length > nodes) return null
		for (const [found, name] of CLOSED)
			for (const e of root.querySelectorAll(found)) {
				const other = renamed(e, name)
				left[left.indexOf(e)] = other
				if (scrolled.has(e)) scrolled.set(other, scrolled.get(e))
			}
		const out = document.implementation.createHTMLDocument('')
		const text = out.importNode(root, true).innerHTML
		out.body.innerHTML = text
		// It is kept only when a browser that reads this text has the same page, as clean: a text can be written so that it is
		// another page once it is read, with what was taken out back in it.
		const same = shape(out.body) === shape(root)
		cleaned(out.body)
		if (text.length > most || !same || out.body.innerHTML !== text) return null
		// Places are counted anew: something before one may be gone.
		return { html: text, scroll: [root, ...left].flatMap((e, i) => (scrolled.has(e) ? [[i - 1, ...scrolled.get(e)]] : [])) }
	}
}
