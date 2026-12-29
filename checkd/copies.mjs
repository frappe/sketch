// The stills themselves, kept next to their pictures: what the Canvas draws where a small picture is not sharp enough. One
// bundle holds the stills of one lot with the sheet they share, compressed together, as they are nearly the same page.
//
// A still is a Prototype's own markup. The reader's browser draws it only in a frame no script runs in, with a CSP that
// lets nothing out (runtime/map/copies.ts), and that is what keeps the reader safe. What is taken out here is taken out so
// that a still asks for nothing and leads nowhere even without that.
import { constants, brotliCompress } from 'node:zlib'
import { promisify } from 'node:util'

// The largest page of all we know is 4.1 MB, with 6,600 elements (forty portraits drawn as SVG).
const MAX_STILL = 8_000_000
const MAX_NODES = 20_000
const MAX_BUNDLE = 16_000_000
// In base64, as sketch/map_recording.py `MAX_COPIES`.
const MAX_PACKED = 4_000_000
// The sheet is put in an XML page as it is.
const NOT_XML = /[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]|[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g
const PICTURE = /^data:(?:image|font|application)\/[^\s"'<>]*$/
const plain = (text) => String(text ?? '').replace(NOT_XML, '')

// How long a text is with its pictures in it, as it is drawn: a page can name one large picture a million times over.
const filled = (text, pictures) => [...text.matchAll(/sketch-pic-(\d+)(?!\d)/g)].reduce((size, [, n]) => size + (pictures[n]?.length ?? 0), text.length)

// One bundle: a line of JSON that says how long each part is, then the parts one after the other (runtime/map/copies.ts
// `read`). `stills` are light and dark: [{ html, scroll }, { html, scroll }?].
export class Bundle {
	#stills = []
	#size
	constructor({ css, fonts, pictures, box }) {
		this.pictures = (pictures ?? []).map((url) => (PICTURE.test(url) ? plain(url) : 'data:,'))
		this.sheet = [plain(css), plain(fonts), ...this.pictures]
		this.box = plain(box)
		// A sheet too large to draw with leaves no room for any still.
		this.#size = filled(this.sheet[0], this.pictures) > MAX_STILL ? MAX_BUNDLE : this.sheet.reduce((n, part) => n + part.length, 0)
	}
	// Its place in the bundle, or -1 when there is no room for it.
	add(themes) {
		const size = themes.reduce((n, still) => n + still.html.length, 0)
		if (this.#size + size > MAX_BUNDLE || themes.some((still) => filled(still.html, this.pictures) > MAX_STILL)) return -1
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

// Runs in the easel (record-lib.mjs `setUp`): `__copy` gives a still without what acts, leads somewhere or asks for something.
export function setUpCopies({ still: most, nodes }) {
	const GONE = new Set('script noscript template iframe frame frameset object embed applet portal link meta base audio video animate animatemotion animatetransform set'.split(' '))
	const LEADS = new Set('action formaction ping target download srcdoc background poster data codebase manifest autofocus loading name'.split(' '))
	// A picture is named by its number (runtime/record/pictures.ts), and a drawn one can go on after it: `sketch-pic-4(%23b)…`.
	const OWN = /^(?:data:image\/|sketch-pic-\d)/i
	const tidy = (e) => {
		for (const a of [...e.attributes]) {
			const name = a.localName.toLowerCase()
			if (name.startsWith('on') || LEADS.has(name)) e.removeAttributeNode(a)
			// A link looks like one by having an address.
			else if (name === 'href' && !a.value.startsWith('#') && !OWN.test(a.value)) a.value = '#'
			// Nothing outside is reached from here either, so its place is as empty as on the picture.
			else if ((name === 'src' || name === 'srcset') && !OWN.test(a.value)) a.value = 'data:,'
		}
	}
	window.__copy = ({ html, scroll }) => {
		const page = new DOMParser().parseFromString(html, 'application/xhtml+xml')
		const root = page.documentElement
		if (page.querySelector('parsererror')) return null
		const scrolled = new Map()
		const all = [...root.querySelectorAll('*')]
		for (const [i, top, left] of scroll) scrolled.set(i < 0 ? root : all[i], [top, left])
		for (const e of all) if (GONE.has(e.localName.toLowerCase())) e.remove()
		const other = page.createTreeWalker(root, NodeFilter.SHOW_COMMENT | NodeFilter.SHOW_PROCESSING_INSTRUCTION)
		const notes = []
		while (other.nextNode()) notes.push(other.currentNode)
		notes.forEach((n) => n.remove())
		const left = [...root.querySelectorAll('*')]
		if (left.length > nodes) return null
		left.forEach(tidy)
		const xml = [...root.childNodes].map((n) => new XMLSerializer().serializeToString(n)).join('')
		// Places are counted anew: something before one may be gone.
		return xml.length > most ? null : { html: xml, scroll: [root, ...left].flatMap((e, i) => (scrolled.has(e) ? [[i - 1, ...scrolled.get(e)]] : [])) }
	}
}
