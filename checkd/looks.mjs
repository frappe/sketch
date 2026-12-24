/**
 * What a person would see is wrong with a page, measured: text cut off, text on
 * text, a table's headers off its cells, a page wider than its screen, a screen left
 * half empty, a card's border inside another card's, a gray card beside an outlined one,
 * coloured text too pale to read, a class that does not exist.
 *
 * `measureLooks` runs inside the page (Playwright serialises it), so it uses
 * nothing from this module. It reports only what can be measured without taste,
 * and never changes the check's status: the agent reads the lines and decides.
 */
export const MAX_LOOKS = 8

export function measureLooks() {
	const found = []
	const quote = (text) => `"${text.trim().replace(/\s+/g, ' ').slice(0, 40)}"`
	const add = (kind, message) => found.push({ kind, message })

	const width = document.documentElement.clientWidth
	if (document.documentElement.scrollWidth > width + 2)
		add('page-too-wide', `the page is ${document.documentElement.scrollWidth}px wide in a ${width}px window, so it scrolls sideways`)

	// A colour, corner or type class no stylesheet has is a made-up name, and draws nothing.
	const real = new Set()
	const collect = (rules) => {
		for (const rule of rules) {
			for (const [, name] of (rule.selectorText ?? '').matchAll(/\.((?:\\.|[\w-])+)/g)) real.add(name.replace(/\\(.)/g, '$1'))
			if (rule.cssRules) collect(rule.cssRules)
		}
	}
	for (const sheet of [...document.styleSheets, ...document.adoptedStyleSheets]) {
		try {
			collect(sheet.cssRules)
		} catch {
			// A sheet from another origin cannot be read.
		}
	}
	const token = /^!?(?:text-ink|bg-surface|border-outline|rounded|text-(?:p-)?(?:\d?xs|sm|base|lg|\d?xl))(?:-[\w-]+)?$/
	for (const name of new Set([...document.body.querySelectorAll('[class]')].flatMap((el) => [...el.classList])))
		if (token.test(name) && !real.has(name)) add('class-unknown', `\`${name}\` is not a class frappe-ui has, so it draws nothing: take a name from the prototype skill's references/tokens.md`)

	// Every line of text on screen, with the box it is painted in.
	const runs = []
	const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
	for (let node = walker.nextNode(); node && runs.length < 1500; node = walker.nextNode()) {
		const el = node.parentElement
		if (!node.data.trim() || !el || el.closest('script,style,svg,canvas,[aria-hidden="true"],.sr-only')) continue
		if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue
		const range = document.createRange()
		range.selectNodeContents(node)
		const full = range.getBoundingClientRect()
		if (full.width < 4 || full.height < 4) continue
		const box = { left: full.left, right: full.right, top: full.top, bottom: full.bottom }
		let ellipsis = false
		let ends = null
		let cut = 0
		let floats = false
		let scrolls = false
		for (let up = el; up && up !== document.body; up = up.parentElement) {
			const style = getComputedStyle(up)
			if (style.position === 'fixed' || style.position === 'sticky' || up.getAttribute('role') === 'dialog') floats = true
			if (style.webkitLineClamp !== 'none') ellipsis = true
			if (style.overflowX === 'visible' && style.overflowY === 'visible') continue
			const clip = up.getBoundingClientRect()
			if (style.overflowX === 'auto' || style.overflowX === 'scroll') scrolls = true
			if (style.textOverflow === 'ellipsis') {
				ellipsis = true
				ends ??= up
			}
			if (!ellipsis && !scrolls && style.overflowX !== 'visible') cut = Math.max(cut, full.right - clip.right, clip.left - full.left)
			box.left = Math.max(box.left, clip.left)
			box.right = Math.min(box.right, clip.right)
			box.top = Math.max(box.top, clip.top)
			box.bottom = Math.min(box.bottom, clip.bottom)
		}
		if (box.right - box.left < 2 || box.bottom - box.top < 4) continue
		if (cut > 4) add('text-cut', `${quote(node.data)} is cut off by ${Math.round(cut)}px, with no ellipsis`)
		// A short label that lost half of itself. A calendar's narrow events (data-dense) are meant to shorten.
		else if (ends && ends.clientWidth < full.width * 0.5 && full.width < 200 && !el.closest('[data-dense]'))
			add('text-squeezed', `${quote(node.data)} shows only ${Math.round((ends.clientWidth / full.width) * 100)}% of itself: give its column more room`)
		runs.push({ el, text: node.data, box, floats })
	}

	// A desktop screen whose content stops above the middle. A form or an empty state (data-short) is short on purpose.
	const content = runs.filter((r) => !r.el.closest('nav,aside,header,footer,[data-slot^="sidebar"]') && r.box.right > 250)
	if (width >= 1024 && content.length && !document.querySelector('[data-short],[role="dialog"]')) {
		const end = Math.max(...content.map((r) => r.box.bottom)) / innerHeight
		if (end < 0.5)
			add('half-empty', `the content stops ${Math.round(end * 100)}% of the way down and the rest is blank: show more real records (a whole week, not one day), give each item more to say, or put what belongs with it underneath`)
	}

	for (let i = 0; i < runs.length; i++) {
		for (let j = i + 1; j < runs.length; j++) {
			const a = runs[i]
			const b = runs[j]
			if (a.floats || b.floats || a.el === b.el) continue
			const across = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left)
			const down = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top)
			if (across > 4 && down > 6) add('text-overlap', `${quote(a.text)} and ${quote(b.text)} are painted on top of each other`)
			else if (down > 8 && across <= 0 && across > -10 && a.el.closest('[data-slot="list-cell"]') !== b.el.closest('[data-slot="list-cell"]'))
				add('columns-crowded', `${quote(a.text)} and ${quote(b.text)} are only ${Math.round(-across)}px apart: the two columns need a gap`)
		}
	}

	// A header sits over its cells when their left edges, or their right edges, meet.
	const edges = (cell) => {
		const rects = [...cell.querySelectorAll('*')]
			.filter((el) => el.checkVisibility() && (el.matches('img,svg,button,input,[class*="lucide-"],[class*="rounded-"]') || [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim())))
			.map((el) => {
				if (el.matches('img,svg,button,input,[class*="lucide-"],[class*="rounded-"]')) return el.getBoundingClientRect()
				const range = document.createRange()
				range.selectNodeContents(el)
				return range.getBoundingClientRect()
			})
			.filter((r) => r.width > 1)
		if (!rects.length && cell.textContent.trim()) {
			const range = document.createRange()
			range.selectNodeContents(cell)
			rects.push(range.getBoundingClientRect())
		}
		return rects.length ? { left: Math.min(...rects.map((r) => r.left)), right: Math.max(...rects.map((r) => r.right)) } : null
	}
	for (const list of document.querySelectorAll('[data-slot="list"]')) {
		const header = list.querySelector('[data-slot="list-header"]')
		const row = list.querySelector('[data-slot="list-row"]')
		if (!header?.checkVisibility() || !row) continue
		const heads = [...header.children]
		const cells = [...row.children].filter((c) => c.matches('[data-slot="list-cell"]'))
		for (const [i, head] of heads.entries()) {
			const h = head.textContent.trim() && edges(head)
			const c = cells[i] && edges(cells[i])
			if (!h || !c) continue
			const off = Math.min(Math.abs(h.left - c.left), Math.abs(h.right - c.right))
			if (off > 3 && off < 40) {
				add('header-off', `the header ${quote(head.textContent)} sits ${Math.round(off)}px off its column`)
				break
			}
		}
	}

	// A frame is a border on all four sides, of something the size of a card. Controls and tables are not cards.
	const framed = (el) => {
		const style = getComputedStyle(el)
		const box = el.getBoundingClientRect()
		return box.width >= 120 && box.height >= 56 && ['Top', 'Right', 'Bottom', 'Left'].every((side) => parseFloat(style[`border${side}Width`]) > 0 && !['none', 'dashed'].includes(style[`border${side}Style`]) && !clear(style[`border${side}Color`]))
	}
	const clear = (color) => color === 'transparent' || /[,/]\s*0\s*\)$/.test(color)
	const paint = (color) => {
		brush.clearRect(0, 0, 1, 1)
		brush.fillStyle = color
		brush.fillRect(0, 0, 1, 1)
		return [...brush.getImageData(0, 0, 1, 1).data]
	}
	const canvas = document.createElement('canvas')
	canvas.width = canvas.height = 1
	const brush = canvas.getContext('2d', { willReadFrequently: true })
	const body = paint(getComputedStyle(document.body).backgroundColor)
	const page = body[3] ? body : [255, 255, 255, 255]
	// Coloured text too pale to read. Gray text is left alone: a placeholder is pale on purpose.
	const light = ([r, g, b]) => [r, g, b].map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0)
	for (const { el, text } of runs) {
		const ink = paint(getComputedStyle(el).color)
		if (ink[3] < 250 || Math.max(...ink.slice(0, 3)) - Math.min(...ink.slice(0, 3)) < 40) continue
		let under = el
		while (under && paint(getComputedStyle(under).backgroundColor)[3] < 250) under = under.parentElement
		const [a, b] = [light(ink), light(under ? paint(getComputedStyle(under).backgroundColor) : page)].sort((x, y) => y - x)
		if ((a + 0.05) / (b + 0.05) < 2.5) add('text-pale', `${quote(text)} is too pale to read: use a darker step of that colour, such as text-ink-red-6`)
	}

	const gray = ([r, g, b, a]) => a > 200 && Math.max(r, g, b) - Math.min(r, g, b) < 6 && Math.abs(r - page[0]) > 3 && Math.abs(r - page[0]) < 40
	const outlined = []
	for (const el of [...document.body.querySelectorAll('div,section,article,li,a,button,label,form,aside')].filter(framed)) {
		if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || el.closest('[role="dialog"],[role="menu"],[role="listbox"],table,[contenteditable]') || el.querySelector(':scope > input, :scope > textarea')) continue
		const name = quote(el.innerText || el.className.toString())
		let outer = el.parentElement
		while (outer && !framed(outer)) outer = outer.parentElement
		if (outer) add('frame-in-frame', `the card ${name} has a border inside another bordered card: give the inner one a gray fill and no border, or take the outer border away`)
		else outlined.push(el)
		if (gray(paint(getComputedStyle(el).backgroundColor))) add('fill-and-border', `the card ${name} has both a border and a gray fill: keep one of them`)
	}

	// Cards that share a row or a column look the same: all outlined, or all gray.
	const beside = (a, b) => {
		const apart = (start, end) => Math.max(a[start], b[start]) - Math.min(a[end], b[end])
		return (Math.abs(a.top - b.top) < 5 && apart('left', 'right') > 0 && apart('left', 'right') <= 32) || (Math.abs(a.left - b.left) < 5 && Math.abs(a.width - b.width) < 9 && apart('top', 'bottom') > 0 && apart('top', 'bottom') <= 32)
	}
	for (const el of outlined.length ? document.body.querySelectorAll('div,section,article,li,a') : []) {
		const box = el.getBoundingClientRect()
		const style = getComputedStyle(el)
		if (box.width < 180 || box.height < 72 || parseFloat(style.borderTopLeftRadius) < 6 || !gray(paint(style.backgroundColor)) || framed(el) || outlined.some((o) => o.contains(el)) || !el.checkVisibility()) continue
		const next = outlined.find((o) => beside(box, o.getBoundingClientRect()))
		if (next) add('cards-mixed', `the gray card ${quote(el.innerText)} sits beside the outlined card ${quote(next.innerText)}: one page has one look, so outline them all, or make them all gray`)
	}

	// The same fault repeats on every row, so two of a kind say enough.
	const seen = {}
	return found.filter((f) => (seen[f.kind] = (seen[f.kind] ?? 0) + 1) <= 2)
}
