/**
 * What a person would see is wrong with a page, measured: text cut off, text on
 * text, text larger than 18px, a table's headers off its cells, a page wider than its screen, a screen left
 * half empty, a card's border inside another card's, a gray card beside an outlined one,
 * coloured text too pale to read, a class that does not exist, uneven padding, a card or
 * a column left mostly blank, titles cut on card after card, bars that are all alike.
 *
 * `measureLooks` runs inside the page (Playwright serialises it), so it uses
 * nothing from this module: what the rules read and share comes first, then each
 * rule as a function, then the one list that runs them, most telling first. It
 * reports only what can be measured without taste, and never changes the check's
 * status: the agent reads the lines and decides.
 */
export const MAX_LOOKS = 8

export function measureLooks() {
	const found = []
	// An svg has no innerText.
	const quote = (text) => `"${(text || 'with no text').trim().replace(/\s+/g, ' ').slice(0, 40)}"`
	const add = (kind, message) => found.push({ kind, message })

	// ------------------------------------------------ what the rules read
	const width = document.documentElement.clientWidth

	// Every line of text on screen, with the box it is painted in.
	const runs = []
	// The same lines at their full size, those below the fold included.
	const texts = []
	const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
	for (let node = walker.nextNode(); node && runs.length < 1500; node = walker.nextNode()) {
		const el = node.parentElement
		if (!node.data.trim() || !el || el.closest('script,style,svg,canvas,[aria-hidden="true"],.sr-only')) continue
		if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue
		const range = document.createRange()
		range.selectNodeContents(node)
		const full = range.getBoundingClientRect()
		if (full.width < 4 || full.height < 4) continue
		texts.push({ el, box: full })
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
			// An inline box clips nothing, whatever its overflow says.
			if (style.display === 'inline' || (style.overflowX === 'visible' && style.overflowY === 'visible')) continue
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
		// `cut` is what is lost with no ellipsis, `ends` the box that ends the line in one, `whole` the width it needs.
		runs.push({ el, text: node.data, box, floats, cut, ends, whole: full.width })
	}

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

	// A frame is a border on all four sides, of something the size of a card. Controls and tables are not cards.
	const clear = (color) => color === 'transparent' || /[,/]\s*0\s*\)$/.test(color)
	const framed = (el) => {
		const style = getComputedStyle(el)
		const box = el.getBoundingClientRect()
		return box.width >= 120 && box.height >= 56 && ['Top', 'Right', 'Bottom', 'Left'].every((side) => parseFloat(style[`border${side}Width`]) > 0 && !['none', 'dashed'].includes(style[`border${side}Style`]) && !clear(style[`border${side}Color`]))
	}
	const gray = ([r, g, b, a]) => a > 200 && Math.max(r, g, b) - Math.min(r, g, b) < 6 && Math.abs(r - page[0]) > 3 && Math.abs(r - page[0]) < 40
	const drawn = (el) => framed(el) || (parseFloat(getComputedStyle(el).borderTopLeftRadius) >= 6 && gray(paint(getComputedStyle(el).backgroundColor)))
	const raised = (el) => framed(el) || (parseFloat(getComputedStyle(el).borderTopLeftRadius) >= 6 && paint(getComputedStyle(el).backgroundColor)[3] > 200)

	// What a card or a column holds: its text, pictures and controls, as one box.
	const marks = [...document.body.querySelectorAll('img,svg,canvas,button,input,[class*="lucide-"],[role="progressbar"],[role="meter"]')].filter((el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true })).map((el) => ({ el, box: el.getBoundingClientRect() })).filter((m) => m.box.width > 2)
	const held = (el) => {
		// A mark that runs past the edge is a decoration, cut on purpose.
		const own = el.getBoundingClientRect()
		const inside = [...texts, ...marks.filter(({ box }) => box.right <= own.right + 1 && box.bottom <= own.bottom + 1)].filter((m) => el.contains(m.el) && m.el !== el)
		if (!inside.length) return null
		const side = (pick, end) => pick(...inside.map((m) => m.box[end]))
		return { left: side(Math.min, 'left'), top: side(Math.min, 'top'), right: side(Math.max, 'right'), bottom: side(Math.max, 'bottom') }
	}

	// Every framed card, with the one it sits in. Those that sit in none are the page's outlined cards.
	const cards = [...document.body.querySelectorAll('div,section,article,li,a,button,label,form,aside')].filter(framed).filter((el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !el.closest('[role="dialog"],[role="menu"],[role="listbox"],table,[contenteditable]') && !el.querySelector(':scope > input, :scope > textarea')).map((el) => {
		let outer = el.parentElement
		while (outer && !framed(outer)) outer = outer.parentElement
		return { el, outer }
	})
	const outlined = cards.filter((card) => !card.outer).map((card) => card.el)

	// ------------------------------------------------ the rules
	const pageTooWide = () => {
		if (document.documentElement.scrollWidth > width + 2)
			add('page-too-wide', `the page is ${document.documentElement.scrollWidth}px wide in a ${width}px window, so it scrolls sideways`)
	}

	// A colour, corner or type class no stylesheet has is a made-up name, and draws nothing.
	const unknownClasses = () => {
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
	}

	const cutText = () => {
		for (const { el, text, cut, ends, whole } of runs) {
			if (cut > 4) add('text-cut', `${quote(text)} is cut off by ${Math.round(cut)}px, with no ellipsis`)
			// A short label that lost half of itself. A calendar's narrow events (data-dense) are meant to shorten.
			else if (ends && ends.clientWidth < whole * 0.5 && whole < 200 && !el.closest('[data-dense]'))
				add('text-squeezed', `${quote(text)} shows only ${Math.round((ends.clientWidth / whole) * 100)}% of itself: give its column more room`)
		}
	}

	// Counts in a row of cards belong to a home, a report or a record. Over the thing people came to work on they compete with it.
	const extraFigures = () => {
		const plain = [...document.querySelectorAll('[data-plain]')].find((el) => el.checkVisibility())
		if (plain && !document.querySelector('[data-record-header]'))
			add('figures-extra', `the ${plain.dataset.plain} figure cards are plain counts: on a screen people work on, write the one that matters in the Toolbar or a legend and remove the cards. On a home page, give them a trend or a target`)
	}

	// A figure in a card that the page also says in words. Short ones (3, 94%) meet by chance, so they are left out.
	const figuresTwice = () => {
		for (const strip of document.querySelectorAll('[data-values]')) {
			if (!strip.checkVisibility()) continue
			const own = strip.dataset.values.split('|').filter((v) => v.length > 3)
			const twice = own.filter((v, i) => own.indexOf(v) !== i || texts.some(({ el }) => !strip.contains(el) && !el.closest('nav,aside:not([data-side])') && el.textContent.includes(v)))
			if (twice.length > 1) add('figures-twice', `the figures ${twice.slice(0, 3).map(quote).join(', ')} in the cards are already on this page: say each once, and take the cards away when nothing new is left in them`)
		}
	}

	// A part of sketch:ui that can tell its own figures are wrong says so itself.
	const figuresOff = () => {
		for (const el of document.querySelectorAll('[data-off]')) if (el.checkVisibility()) add('figures-off', el.dataset.off)
	}

	const cutTitles = () => {
		const short = runs.filter((r) => r.ends && r.ends.clientWidth < r.whole - 2 && r.whole < 360 && Number(getComputedStyle(r.el).fontWeight) >= 500 && !r.floats && !r.el.closest('nav,[data-dense]'))
		if (short.length > 2) add('titles-cut', `${short.length} titles end in "…", such as ${quote(short[0].text)}: give them a wider column, a second line, or shorter words`)
	}

	// One heading leads a page at 18px and the rest is 16, 14 and 13. The time in a ring (data-dial) is read from afar.
	const bigText = () => {
		const big = runs.filter((r) => r.text.trim().length > 2 && parseFloat(getComputedStyle(r.el).fontSize) > 18.5 && !r.el.closest('[data-dial],[class*="chart"],[data-slot^="chart"]'))
		if (big.length) add('text-big', `${quote(big[0].text)} is ${Math.round(parseFloat(getComputedStyle(big[0].el).fontSize))}px: 18px (\`text-2xl-semibold\`) is the largest text here, once a page, unless the user asked for bigger. Titles under it are \`text-lg-semibold\`, the rest \`text-base\` and \`text-sm\``)
	}

	const sameBars = () => {
		const meters = [...document.querySelectorAll('[role="progressbar"],[role="meter"]')].filter((el) => el.checkVisibility()).map((el) => Number(el.getAttribute('aria-valuenow')))
		if (meters.length > 3 && Math.max(...meters) - Math.min(...meters) <= 5 && !meters.includes(100)) add('bars-same', `all ${meters.length} bars are at about ${Math.round(meters[0])}%, so they say nothing: show a figure that differs, or leave the bars out`)
	}

	// A desktop screen whose content stops above the middle. A form or an empty state (data-short) is short on purpose,
	// and a list or a grid of six is a finished page.
	const halfEmpty = () => {
		const content = runs.filter((r) => !r.el.closest('nav,aside,header,footer,[data-slot^="sidebar"]') && r.box.right > 250)
		const listed = [...document.querySelectorAll('[data-slot="list-row"],article,li,[data-canvas-item]')].filter((el) => !el.closest('nav,aside') && el.offsetHeight >= 40 && el.checkVisibility()).length
		if (width >= 1024 && content.length && listed < 6 && !document.querySelector('[data-short],[role="dialog"]')) {
			const end = Math.max(...content.map((r) => r.box.bottom)) / innerHeight
			if (end < 0.5)
				add('half-empty', `the content stops ${Math.round(end * 100)}% of the way down and the rest is blank: show more records of the same kind (a whole week, not one day), or make the main thing larger. Or let it end there: do not add figures or another topic to fill it`)
		}
	}

	const textOverlaps = () => {
		const block = (el) => (getComputedStyle(el).display.startsWith('inline') ? block(el.parentElement) : el)
		const blocks = runs.map((r) => (r.floats ? null : block(r.el)))
		for (let i = 0; i < runs.length; i++) {
			for (let j = i + 1; j < runs.length; j++) {
				const a = runs[i]
				const b = runs[j]
				// Words of one paragraph wrap around each other: their boxes meet, the words do not.
				if (a.floats || b.floats || a.el === b.el || blocks[i] === blocks[j]) continue
				const across = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left)
				const down = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top)
				if (across > 4 && down > 6) add('text-overlap', `${quote(a.text)} and ${quote(b.text)} are painted on top of each other`)
				else if (down > 8 && across <= 0 && across > -10 && a.el.closest('[data-slot="list-cell"]') !== b.el.closest('[data-slot="list-cell"]'))
					add('columns-crowded', `${quote(a.text)} and ${quote(b.text)} are only ${Math.round(-across)}px apart: the two columns need a gap`)
			}
		}
	}

	// A header sits over its cells when their left edges, or their right edges, meet.
	const headersOff = () => {
		const edges = (cell) => {
			const rects = [...cell.querySelectorAll('*')]
				.filter((el) => el.checkVisibility() && (el.matches('img,svg,button,input,[class*="lucide-"],[class*="rounded-"]') || [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim())))
				.map((el) => {
					// A ghost badge is rounded and draws nothing: what people see is its text.
					const paint = getComputedStyle(el)
					const ghost = paint.backgroundColor === 'rgba(0, 0, 0, 0)' && !parseFloat(paint.borderTopWidth)
					if (el.matches('img,svg,button,input,[class*="lucide-"]') || (el.matches('[class*="rounded-"]') && !(ghost && el.textContent.trim()))) return el.getBoundingClientRect()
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
	}

	// Coloured text too pale to read. Gray text is left alone: a placeholder is pale on purpose.
	const paleText = () => {
		const light = ([r, g, b]) => [r, g, b].map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0)
		for (const { el, text } of runs) {
			const ink = paint(getComputedStyle(el).color)
			if (ink[3] < 250 || Math.max(...ink.slice(0, 3)) - Math.min(...ink.slice(0, 3)) < 40) continue
			let under = el
			while (under && paint(getComputedStyle(under).backgroundColor)[3] < 250) under = under.parentElement
			const [a, b] = [light(ink), light(under ? paint(getComputedStyle(under).backgroundColor) : page)].sort((x, y) => y - x)
			if ((a + 0.05) / (b + 0.05) < 2.5) add('text-pale', `${quote(text)} is too pale to read: use a darker step of that colour, such as text-ink-red-6`)
		}
	}

	const unevenPadding = () => {
		const px = (n) => `${Math.max(0, Math.round(n))}px`
		// A row's box is seen when the pointer is on it, so its gaps to the card's edges show then.
		const lit = (el) => /(^|\s)hover:!?bg-/.test(el.className?.toString() ?? '') || (el.matches('a,button,[role="button"]') && el.querySelector(':scope > [class*="group-hover:bg-"]'))
		for (const el of [...document.body.querySelectorAll('div,section,article,li,a,form')]) {
			const box = el.getBoundingClientRect()
			if (box.width < 180 || box.height < 64 || box.height > innerHeight * 3 || !drawn(el) || !el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || el.closest('nav,aside,header,[role="dialog"],[role="menu"],[role="listbox"],[contenteditable],[data-dense],[data-chat],[data-canvas]')) continue
			// A board's column or a tray holds cards, and a prompt box holds a field: neither is laid out as a card.
			if (el.querySelector('textarea,[draggable="true"],[data-slot="kanban-card"]') || [...el.querySelectorAll('div,section,article,li,a')].filter((d) => d.offsetHeight >= 48 && d.offsetWidth >= 120 && raised(d)).length > 1) continue
			const inner = held(el)
			if (!inner) continue
			const gap = { left: inner.left - box.left, top: inner.top - box.top, right: box.right - inner.right, bottom: box.bottom - inner.bottom }
			const name = quote(el.innerText)
			const scrolls = [el, ...el.querySelectorAll('*')].some((e) => e.scrollHeight > e.clientHeight + 4 && ['auto', 'scroll'].includes(getComputedStyle(e).overflowY))
			const bleeds = marks.some((m) => m.el.matches('canvas,svg,img') && el.contains(m.el) && m.box.width > box.width * 0.8)
			const row = [...el.querySelectorAll('a,button,li,div')].find((r) => lit(r) && r.getBoundingClientRect().width > box.width * 0.8)
			const at = row?.getBoundingClientRect()
			const sides = at && at.left - box.left
			const above = at && at.top - box.top
			if (at && sides > 1.5 && sides < 24 && above < 24 && Math.abs(above - sides) > 2) add('padding-uneven', `the first row in the card ${name} has ${px(above)} above it and ${px(sides)} beside it, which shows when the pointer is on it: make the two equal`)
			else if (!bleeds && !scrolls && gap.left < 40 && (gap.top < 5 || gap.left < 5 || gap.bottom < 5)) add('padding-uneven', `the card ${name} has its content ${px(Math.min(gap.top, gap.left, gap.bottom))} from its edge: give it the same padding on every side`)
			else if (!bleeds && !scrolls && gap.left >= 5 && gap.left < 40 && ((gap.top > gap.left + 14 && Math.abs(gap.top - gap.bottom) > 8) || gap.top < gap.left - 10)) add('padding-uneven', `the card ${name} has ${px(gap.top)} above its content and ${px(gap.left)} beside it: make the two equal`)
			// A plan's tables are placed over their room, not inside it.
			const covered = [...texts, ...marks].some((m) => !el.contains(m.el) && m.box.left > box.left && m.box.right < box.right && m.box.top > inner.bottom && m.box.bottom < box.bottom)
			if (width >= 1024 && !bleeds && !scrolls && !covered && gap.top < 40 && gap.bottom > Math.max(110, box.height * 0.4)) add('card-hollow', `the bottom ${Math.round((gap.bottom / box.height) * 100)}% of the card ${name} is blank: let it end where its content does`)
		}
	}

	// Columns side by side end near each other, or the page looks unfinished on one side.
	const shortColumns = () => {
		// A column that is itself a picture, or a field, is as long as it is drawn.
		const solid = (el) => el.matches('img,svg,canvas,video,iframe,textarea,input,button')
		for (const el of width >= 1024 ? document.body.querySelectorAll('div,main,section') : []) {
			if (!/grid|flex/.test(getComputedStyle(el).display) || el.children.length < 2 || el.children.length > 3 || el.querySelector(':scope > [data-beside]') || el.closest('nav,aside,header,[role="dialog"]')) continue
			const columns = [...el.children].map((c) => ({ c, box: c.getBoundingClientRect() })).filter(({ box }) => box.width > 200)
			if (columns.length !== el.children.length || columns.some(({ c, box }) => Math.abs(box.top - columns[0].box.top) > 4 || c.matches('aside,nav') || [c, ...c.querySelectorAll('*')].some((e) => e.clientHeight > 300 && ['auto', 'scroll'].includes(getComputedStyle(e).overflowY)))) continue
			const ends = columns.map(({ c, box }) => ({ c, end: solid(c) || drawn(c) ? box.bottom : Math.max(box.top, ...[...c.querySelectorAll('div,section,article,a,li')].filter(drawn).map((d) => d.getBoundingClientRect().bottom), held(c)?.bottom ?? 0), top: box.top })).sort((a, b) => a.end - b.end)
			const [first, last] = [ends[0], ends[ends.length - 1]]
			if (last.end - first.end > 260 && first.end - first.top < (last.end - last.top) * 0.62) add('column-short', `the column ${quote(first.c.innerText)} ends ${Math.round(last.end - first.end)}px above the one beside it: let the page be one column, or put what the short one says into the other. Do not add a topic to fill it`)
		}
	}

	const framesInFrames = () => {
		for (const { el, outer } of cards) {
			const name = quote(el.innerText || el.className.toString())
			if (outer) add('frame-in-frame', `the card ${name} has a border inside another bordered card: take the outer border away, or give the inner one a gray fill and no border`)
			if (gray(paint(getComputedStyle(el).backgroundColor))) add('fill-and-border', `the card ${name} has both a border and a gray fill: keep one of them`)
		}
	}

	// A side column is one thing with one edge: boxes drawn down it bring back the lines it saves.
	const boxedColumn = () => {
		const stacked = outlined.filter((el) => el.closest('[data-side]'))
		if (stacked.length > 2) add('column-boxed', `${stacked.length} boxes such as ${quote(stacked[0].innerText)} each have a border in the side column: use plain Rows, with space between them`)
	}

	// A side column that lists the people or things already in the list beside it. A plan names them where they sit.
	const sideRepeatsList = () => {
		const side = [...document.querySelectorAll('[data-side]')].find((el) => el.checkVisibility())
		if (side && !document.querySelector('[data-canvas]')) {
			const names = [...side.querySelectorAll('[data-slot="list-row"]')].map((row) => texts.find((t) => row.contains(t.el))?.el.textContent.trim()).filter(Boolean)
			const said = names.filter((name) => texts.some(({ el }) => !side.contains(el) && !el.closest('nav,aside') && el.textContent.trim() === name))
			if (names.length > 2 && said.length === names.length) add('list-twice', `the side column lists ${said.slice(0, 3).map(quote).join(', ')}, who are already in the list beside it: take the side column away, and show what it adds in their own rows`)
		}
	}

	// One list is the page: it needs no card around it.
	const listInCard = () => {
		const frames = outlined.filter((el) => el.matches('section') && el.querySelector('[data-rows],[data-table]'))
		if (outlined.length === 1 && frames.length === 1 && !document.querySelector('[data-record-header]')) add('list-boxed', `the list ${quote(frames[0].innerText)} is alone on the page in a card: take the Panel away and let the rows stand on the page (\`Panel bare\` keeps the title)`)
	}

	// A group's heading that every row under it says again.
	const headingTwice = () => {
		for (const band of document.querySelectorAll('[data-rows] > section')) {
			const heading = band.querySelector(':scope > h3')
			const rows = [...band.querySelectorAll('[data-slot="list-row"]')]
			if (!heading?.checkVisibility() || rows.length < 2) continue
			const word = heading.dataset.label
			if (word && rows.every((row) => texts.some((t) => row.contains(t.el) && t.el.textContent.trim() === word))) add('heading-twice', `every row under ${quote(word)} says ${quote(word)} again: leave it out of the rows`)
		}
	}

	// The same names in the sidebar and on the page beside it.
	const sidebarRepeatsPage = () => {
		const pinned = [...document.querySelectorAll('[data-slot^="sidebar"] a, aside:not([data-side]) nav a')].filter((a) => a.checkVisibility()).map((a) => texts.find((t) => a.contains(t.el))?.el.textContent.trim()).filter(Boolean)
		const again = [...new Set(pinned)].filter((name) => texts.some(({ el }) => el.textContent.trim() === name && !el.closest('nav,aside,header,[data-slot^="sidebar"]')))
		if (again.length > 3 && again.length > pinned.length * 0.6) add('list-twice', `the sidebar lists ${again.slice(0, 3).map(quote).join(', ')}, which are the page beside it: take that group out of the sidebar`)
	}

	// frappe-ui's own size is the default one. An icon alone may be larger, for a thumb in a phone's header.
	const bigButtons = () => {
		const large = [...document.querySelectorAll('button,a')].filter((el) => el.checkVisibility() && ['h-8 px-2.5 text-base-medium', 'h-10 px-3 text-lg-medium'].some((names) => names.split(' ').every((name) => el.classList.contains(name))))
		if (large.length) add('button-big', `${large.length === 1 ? 'the button' : `${large.length} buttons such as`} ${quote(large[0].innerText)} ${large.length === 1 ? 'is' : 'are'} larger than frappe-ui's default: leave \`size\` out, unless the user asked for bigger buttons`)
	}

	// One black button leads a screen. The same one on card after card leads nowhere.
	const blackButtons = () => {
		const black = [...document.querySelectorAll('button,a')].filter((el) => el.checkVisibility() && el.offsetWidth > 40 && page[0] > 200 && ((c) => c[3] > 200 && Math.max(...c.slice(0, 3)) < 70)(paint(getComputedStyle(el).backgroundColor))).map((el) => el.innerText.trim()).filter(Boolean)
		const often = black.find((text) => black.filter((t) => t === text).length > 2)
		if (often) add('black-repeated', `${black.filter((t) => t === often).length} black buttons all say ${quote(often)}: make them gray (no \`variant\`), and keep black for the one main action of the screen`)
	}

	// A column of dashes makes every row look unfinished.
	const blankColumns = () => {
		for (const el of document.querySelectorAll('[data-blank]')) if (el.checkVisibility()) add('column-blank', `most rows have nothing under ${el.dataset.blank.split('|').map(quote).join(' and ')}: take the column out, and put the few values it has in the line under the title`)
	}

	// The last row of a small grid of cards holds one card, alone.
	const cardAlone = () => {
		for (const el of width >= 1024 ? document.body.querySelectorAll('div,ul,section') : []) {
			if (getComputedStyle(el).display !== 'grid' || el.children.length < 4 || el.children.length > 13 || !el.checkVisibility() || el.closest('nav,aside,[role="dialog"],[data-canvas],[data-dense]')) continue
			const boxes = [...el.children].map((c) => c.getBoundingClientRect())
			const first = boxes.filter((b) => Math.abs(b.top - boxes[0].top) < 5).length
			const last = boxes.filter((b) => Math.abs(b.top - boxes.at(-1).top) < 5)
			if (first < 3 || last.length !== 1 || last[0].width > boxes[0].width * 1.2 || boxes[0].width < 180 || boxes[0].height < 72) continue
			const even = [4, 3, 2].find((n) => n !== first && boxes.length % n !== 1)
			add('card-alone', `the last of the ${boxes.length} cards from ${quote(el.children[0].innerText)} on is alone in its row: ${even ? `use ${even} columns` : 'use Rows'}`)
		}
	}

	// The same fault on small things: tables on a plan, tiles in a grid. One or two may be a callout or a picked option.
	const tintedBoxes = () => {
		const tinted = ([r, g, b, a]) => a > 200 && Math.max(r, g, b) - Math.min(r, g, b) >= 6 && Math.min(r, g, b) > 200
		const edged = (style) => ['Top', 'Right', 'Bottom', 'Left'].every((side) => parseFloat(style[`border${side}Width`]) > 0 && style[`border${side}Style`] === 'solid' && !clear(style[`border${side}Color`]))
		const boxed = [...document.body.querySelectorAll('div,button,a,li,article,section')].filter((el) => {
			const style = getComputedStyle(el)
			return el.offsetWidth >= 36 && el.offsetHeight >= 32 && edged(style) && tinted(paint(style.backgroundColor)) && el.checkVisibility() && !el.closest('nav,aside,[data-dense],[role="alert"]')
		})
		if (boxed.length > 3) add('fill-and-border', `${boxed.length} boxes such as ${quote(boxed[0].innerText || 'one with no text')} have both a coloured fill and a border: drop the border`)
	}

	// Cards that share a row or a column look the same: all outlined, or all gray.
	const mixedCards = () => {
		const beside = (a, b) => {
			const apart = (start, end) => Math.max(a[start], b[start]) - Math.min(a[end], b[end])
			return (Math.abs(a.top - b.top) < 5 && apart('left', 'right') > 0 && apart('left', 'right') <= 32) || (Math.abs(a.left - b.left) < 5 && Math.abs(a.width - b.width) < 9 && apart('top', 'bottom') > 0 && apart('top', 'bottom') <= 32)
		}
		for (const el of outlined.length ? document.body.querySelectorAll('div,section,article,li,a') : []) {
			const box = el.getBoundingClientRect()
			const style = getComputedStyle(el)
			if (box.width < 180 || box.height < 72 || parseFloat(style.borderTopLeftRadius) < 6 || !gray(paint(style.backgroundColor)) || framed(el) || outlined.some((o) => o.contains(el)) || el.closest('[data-canvas]') || !el.checkVisibility()) continue
			const next = outlined.find((o) => beside(box, o.getBoundingClientRect()))
			if (next) add('cards-mixed', `the gray card ${quote(el.innerText)} sits beside the outlined card ${quote(next.innerText)}: one page has one look, so outline them all, or make them all gray`)
		}
	}

	// Most telling first: check keeps the first MAX_LOOKS of a page.
	const rules = [
		pageTooWide,
		unknownClasses,
		cutText,
		extraFigures,
		figuresTwice,
		figuresOff,
		cutTitles,
		bigText,
		sameBars,
		halfEmpty,
		textOverlaps,
		headersOff,
		paleText,
		unevenPadding,
		shortColumns,
		framesInFrames,
		boxedColumn,
		sideRepeatsList,
		listInCard,
		headingTwice,
		sidebarRepeatsPage,
		bigButtons,
		blackButtons,
		blankColumns,
		cardAlone,
		tintedBoxes,
		mixedCards,
	]
	// Something to read (`sketch:page`) has its own type and layout, so there only what is broken counts.
	const broken = [pageTooWide, unknownClasses, cutText, textOverlaps, headersOff, paleText]
	for (const rule of document.querySelector('[data-reading]') ? broken : rules) rule()

	// The same fault repeats on every row, so two of a kind say enough. The second says how many `more` there were.
	const seen = {}
	return found.filter((f) => {
		const same = (seen[f.kind] ??= [])
		if (same.length === 2) same[1].more = (same[1].more ?? 0) + 1
		return same.length < 2 && same.push(f)
	})
}
