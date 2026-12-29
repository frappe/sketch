// The recording on show: fetched by its stamp, and swapped for a newer one in place. While one is being made, the server
// is asked how far it is.
import { ref, shallowRef, watch } from 'vue'
import { toast } from 'frappe-ui'
import type { Rect4, Recording, Tall } from '../record/types'
import { call } from '../shell/api'
import { shown } from '../shell/theme'
import { boot, type MapState } from './boot'

// `pics`: the number of a tile's picture in light and in dark, by its key (sketch/map_recording.py `clean`).
// `tall`: what scrolls on it. `parts`: the same pair for the part of the page a set of variants is, cut out of its picture.
// A recording made before options and states were drawn has neither `sets` nor `states`.
type Pair = [number, number]
type Stored = Omit<Recording, 'sets' | 'states'> & Partial<Pick<Recording, 'sets' | 'states'>> & { pics: Record<string, Pair>; parts?: Record<string, Pair>; tall?: Record<string, Tall> }

const POLL_MS = 2500
const RETRY_MS = 15000

export const status = ref<MapState>(boot.map)
// `fresh`: it was made from the prototype as it was when it was fetched, so it holds every change made before that.
export const recording = shallowRef<{ map: Stored; stamp: string; fresh: boolean } | null>(null)
// The recording is there but could not be fetched.
export const unreachable = ref(false)
export const retrying = ref(false)

async function read<T>(file: string): Promise<T> {
	const res = await fetch(boot.base + file, { credentials: 'same-origin', cache: recording.value?.map.pending ? 'reload' : 'default' })
	if (!res.ok) throw new Error(String(res.status))
	return res.json()
}

async function load(stamp: string) {
	if (!stamp || stamp !== status.value.stamp) return
	try {
		// The font too: the words of a flow are measured before they are drawn (flow.ts).
		const [map] = await Promise.all([read<Stored>(`${stamp}/map.json`), document.fonts.load('16px InterVar').catch(() => [])])
		if (stamp === status.value.stamp) recording.value = { map, stamp, fresh: status.value.state === 'fresh' }
	} catch {
		unreachable.value = !recording.value
		// The map before it is on show, so nobody is told: it is tried again.
		if (recording.value) setTimeout(() => load(stamp), RETRY_MS)
	}
}
// With a change made from here (edits.ts) still to come, one of the prototype as it was in between is not shown: what was
// undone since has no picture on it.
let edited = () => false
export const waitWhile = (test: () => boolean) => void (edited = test)
watch(
	() => [status.value.stamp, status.value.state] as const,
	([stamp, state]) => {
		if (stamp !== recording.value?.stamp && !(recording.value && state !== 'fresh' && edited())) load(stamp)
	},
	{ immediate: true },
)

// Asked again while a recording is on its way, and only while somebody looks at the tab.
let timer: ReturnType<typeof setTimeout> | undefined
function schedule() {
	clearTimeout(timer)
	if (status.value.recording && !document.hidden) timer = setTimeout(poll, failed ? RETRY_MS : POLL_MS)
}
let failed = false
async function poll() {
	try {
		const was = status.value.recording
		status.value = await read<MapState>('state.json')
		failed = false
		// Its options and states can come under the same stamp.
		if (was && !status.value.recording && recording.value?.map.pending) load(status.value.stamp)
	} catch (e) {
		failed = true
		// Deleted, or not this reader's any more: there is nothing to wait for.
		if (/^40[134]$/.test((e as Error).message)) status.value = { ...status.value, recording: false }
	}
	schedule()
}
// Back at the canvas: the agent may have changed the prototype while the person was with it.
export function onReturn(ask: () => void) {
	document.addEventListener('visibilitychange', () => !document.hidden && ask())
	window.addEventListener('focus', ask)
}
document.addEventListener('visibilitychange', schedule)
onReturn(() => void refresh())
schedule()

// The prototype was changed from here: the server is asked, and says a new recording is on its way (sketch/maps.py `opened`).
export function refresh() {
	clearTimeout(timer)
	return poll()
}

export async function retry() {
	retrying.value = true
	const next = await call<MapState>('record_map').catch(() => null)
	retrying.value = false
	if (!next?.recording) toast.error('The canvas could not be updated. Try again in a few minutes.')
	if (next) status.value = next
	schedule()
}

// A picture of a tile: small (640 by 400), large (2560 by 1600), or only the part of the page it is about, at twice its
// size. '' when the recording has none.
export function picUrl(key: string, size: 's' | 'l' | 'p') {
	const r = recording.value
	const n = (size === 'p' ? r?.map.parts : r?.map.pics)?.[key]?.[shown.value === 'dark' ? 1 : 0]
	return r && n !== undefined ? `${boot.base}${r.stamp}/${n}-${size}.webp` : ''
}

// What scrolls on that picture, each with the address of its tall one.
export type Scrolls = { over: Rect4[]; parts: { at: Rect4; top: number; full: number; url: string }[] }
export function scrollsOf(key: string): Scrolls {
	const r = recording.value
	const tall = r?.map.tall?.[key]
	if (!r || !tall) return { over: [], parts: [] }
	const theme = shown.value === 'dark' ? 1 : 0
	return { over: tall.over, parts: tall.parts.map(({ at, top, full, pics }) => ({ at, top, full, url: `${boot.base}${r.stamp}/${pics[theme]}-t.webp` })) }
}
