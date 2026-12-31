// The Desktop / Phone view of the Viewer. Which phone, whether its frame is drawn and the zoom live in the shell's URL
// (?device=iphone-16&bezel=0&zoom=75), so a link opens the same view. No device means Desktop. In Phone view the
// Prototype's frame is drawn at the device's exact CSS size and scaled; every rect the frame reports is then mapped onto
// the shell's own coordinates here (`toShell`), and the few the shell sends back are mapped the other way, so the pins,
// outlines and boxes drawn over the frame sit where they did in Desktop view.
import { computed, reactive } from 'vue'
import { useWindowSize } from '@vueuse/core'
import { canvas } from './canvas'
import { DEFAULT_PHONE, deviceOf } from './devices'
import { replaceAddress } from '../shared/backCloses'
import type { FromFrame, Rect } from '../shared/protocol'
import { INSET, type Corner } from './corner'
import { phone as narrow } from '../shared/phone'

// The window itself is a phone's. The shell calls it `narrow`: its own `phone` is the Phone view.
export { narrow }

// Between Share and what rests under it or ends before it.
export const GAP = 8

export const ZOOMS = ['100', '75', '50'] as const

function read() {
	const q = new URLSearchParams(location.search)
	const d = q.get('device') ?? ''
	return {
		device: d === 'phone' ? DEFAULT_PHONE : deviceOf(d) ? d : 'desktop',
		frame: q.get('bezel') !== '0',
		zoom: (ZOOMS as readonly string[]).includes(q.get('zoom') ?? '') ? (q.get('zoom') as string) : 'fit',
	}
}

// Where the Demo pill rests, while it shows: the annotate bar sits beside or above it (Toolbar.vue). The pill never moves for the bar.
export const chrome = reactive({
	pill: null as null | { left: number; top: number; right: number; bottom: number; corner: Corner },
	// Where the annotate bar rests, while it is open: the toasts stand above it (toasts.ts).
	bar: null as null | { left: number; top: number; right: number; bottom: number },
	// The size of Share, while it holds the window's top right corner (ShareButton.vue). It never moves.
	share: null as null | { width: number; height: number },
	// The box at the bottom of a phone's screen, and how far the page moved up for it (dock.ts).
	dock: null as null | { left: number; top: number; right: number; bottom: number; lift: number },
	// A sheet of the annotate bar's own is up on a phone: the comments, the notes or the tweaks.
	sheet: false,
	// The Demo card is open over a phone's page: it stands where the bar does.
	card: false,
})
// The pill and the bar step aside for either, or they would lie over it.
export const stepAside = computed(() => !!chrome.dock || chrome.sheet)

// Where something `width` wide rests when it was dragged to the top: under Share, if they would meet.
export function belowShare(at: { left: number; top: number }, width: number) {
	const s = chrome.share
	const meet = s && at.top < INSET + s.height && at.left + width > vw.value - INSET - s.width - GAP
	return meet ? { left: at.left, top: INSET + s.height + GAP } : at
}

export const view = reactive({
	...read(),
	// The phone the Phone button goes back to.
	lastPhone: DEFAULT_PHONE,
	// Where the frame's screen is on the shell, its size there, and how much it is scaled (Shell.vue measures it).
	ox: 0,
	oy: 0,
	w: 0,
	h: 0,
	s: 1,
})
if (view.device !== 'desktop') view.lastPhone = view.device

const { width: vw } = useWindowSize()
// A window under 640px is a phone already: the page fills it, as it always did, and there is nothing to switch. The
// canvas is drawn across the whole window, so it leaves the phone while it is open.
export const WIDE = 640
export const phone = computed(() => view.device !== 'desktop' && vw.value >= WIDE && !canvas.open)
// The page and what is drawn over it move up together, so every rect the frame reports still holds.
const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
export const lift = computed(() =>
	narrow.value
		? { transform: `translateY(${-(chrome.dock?.lift ?? 0)}px)`, transition: calm ? 'none' : 'transform 260ms cubic-bezier(0.32, 0.72, 0, 1)' }
		: null,
)
// In Phone view what is drawn over the frame is cut to its screen: an element scrolled out of it has no pin or outline on
// the bezel. clip-path, not overflow, since the layers inside are position: fixed.
export const screenClip = computed(() =>
	phone.value
		? { position: 'fixed', left: `${view.ox}px`, top: `${view.oy}px`, width: `${view.w}px`, height: `${view.h}px`, clipPath: 'inset(0)' }
		: lift.value && { position: 'fixed', inset: '0', ...lift.value },
)

// The URL carries only what is not the default, and only the parts that matter to the device.
export function setView(device: string, frame = view.frame, zoom = view.zoom) {
	view.device = device
	view.frame = frame
	view.zoom = zoom
	if (device !== 'desktop') view.lastPhone = device
	const q = new URLSearchParams(location.search)
	for (const k of ['device', 'bezel', 'zoom']) q.delete(k)
	if (device !== 'desktop') q.set('device', device)
	if (device !== 'desktop' && !frame) q.set('bezel', '0')
	if (device !== 'desktop' && zoom !== 'fit') q.set('zoom', zoom)
	const search = q.toString()
	replaceAddress(location.pathname + (search ? `?${search}` : '') + location.hash)
}

// ---- Frame coordinates <-> shell coordinates --------------------------------------------------
const R = (r: Rect): Rect => ({ x: r.x * view.s + view.ox, y: r.y * view.s + view.oy, w: r.w * view.s, h: r.h * view.s })
const Rn = (r: Rect | null | undefined) => (r ? R(r) : (r ?? null))
const X = (x: number) => x * view.s + view.ox
const Y = (y: number) => y * view.s + view.oy
const rectMap = <T extends Rect | null>(m: Record<string, T>) => Object.fromEntries(Object.entries(m).map(([k, r]) => [k, Rn(r)]))

export const toShellRect = (r: Rect): Rect => (phone.value ? R(r) : r)
export const toFrameRect = (r: Rect): Rect =>
	phone.value ? { x: (r.x - view.ox) / view.s, y: (r.y - view.oy) / view.s, w: r.w / view.s, h: r.h / view.s } : r

// What the frame said, in the shell's coordinates. Desktop view is the identity.
export function toShell<K extends keyof FromFrame>(type: K, data: FromFrame[K]): FromFrame[K] {
	if (!phone.value) return data
	const d = data as any
	switch (type) {
		case 'layout':
			return { ...d, layers: d.layers.map(R) }
		case 'hover':
			return { ...d, rect: Rn(d.rect), lines: d.lines.map((l: any) => ({ ...l, ...R(l), lx: X(l.lx), ly: Y(l.ly) })) }
		case 'drag':
			return { rect: Rn(d.rect) } as any
		case 'pick':
			return { ...d, rect: R(d.rect), x: X(d.x), y: Y(d.y) }
		case 'rects':
			return { ...d, map: rectMap(d.map) }
		case 'track':
			return { ...d, map: rectMap(d.map), near: rectMap(d.near) }
		case 'model':
			return { ...d, sets: d.sets.map((s: any) => ({ ...s, rect: Rn(s.rect) })) }
		case 'review:boxes':
			return { ...d, boxes: d.boxes.map((b: any) => ({ ...b, rect: Rn(b.rect) ?? undefined })) }
		case 'tweak:rects':
			return {
				...d,
				sel: Rn(d.sel),
				others: d.others.map(R),
				faint: d.faint.map(R),
				hover: Rn(d.hover),
				hl: d.hl.map(R),
			}
		case 'tweak:info':
			return d.say ? { ...d, say: { ...d.say, x: X(d.say.x), y: Y(d.say.y) } } : d
		default:
			return data
	}
}
