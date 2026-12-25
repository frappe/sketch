// The recording on show: fetched by its stamp, and swapped for a newer one in place. While one is being made, the server
// is asked how far it is.
import { ref, shallowRef, watch } from 'vue'
import { toast } from 'frappe-ui'
import type { Recording } from '../record/types'
import { call } from '../shell/api'
import { shown } from '../shell/theme'
import { boot, type MapState } from './boot'

// `pics`: the number of a tile's picture in light and in dark, by its key (sketch/maps.py `clean`).
type Stored = Recording & { pics: Record<string, [number, number]> }

const POLL_MS = 2500

export const status = ref<MapState>(boot.map)
export const recording = shallowRef<{ map: Stored; stamp: string } | null>(null)
// The recording is there but could not be fetched.
export const unreachable = ref(false)
export const retrying = ref(false)

async function read<T>(file: string): Promise<T> {
	const res = await fetch(boot.base + file, { credentials: 'same-origin' })
	if (!res.ok) throw new Error(String(res.status))
	return res.json()
}

watch(
	() => status.value.stamp,
	async (stamp) => {
		if (!stamp) return
		try {
			// The font too: the words of a flow are measured before they are drawn (flow.ts).
			const [map] = await Promise.all([read<Stored>(`${stamp}/map.json`), document.fonts.load('16px InterVar').catch(() => [])])
			if (stamp === status.value.stamp) recording.value = { map, stamp }
		} catch {
			unreachable.value = !recording.value
		}
	},
	{ immediate: true },
)

// Asked again while a recording is on its way, and only while somebody looks at the tab.
let timer: ReturnType<typeof setTimeout> | undefined
function schedule() {
	clearTimeout(timer)
	if (status.value.recording && !document.hidden) timer = setTimeout(poll, POLL_MS)
}
async function poll() {
	status.value = await read<MapState>('state.json').catch(() => status.value)
	schedule()
}
document.addEventListener('visibilitychange', schedule)
schedule()

export async function retry() {
	retrying.value = true
	const next = await call<MapState>('record_map').catch(() => null)
	retrying.value = false
	if (!next?.recording) toast.error('The map could not be started. Try again in a few minutes.')
	if (next) status.value = next
	schedule()
}

// A picture of a tile: small (640 by 400) or large (2560 by 1600). '' when the recording has none.
export function picUrl(key: string, size: 's' | 'l') {
	const r = recording.value
	const n = r?.map.pics[key]?.[shown.value === 'dark' ? 1 : 0]
	return r && n !== undefined ? `${boot.base}${r.stamp}/${n}-${size}.webp` : ''
}
