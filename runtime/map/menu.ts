// What can be done with a tile, and with the empty canvas: one list, whether it opens from the three dots, a right click, a
// long press or the keyboard (TileDots.vue, CanvasMenu.vue).
import { h } from 'vue'
import { KeyboardShortcut, toast, type DropdownOptions } from 'frappe-ui'
import { prototypeUrl } from './boot'
import { fitAll } from './camera'
import { linkTo } from './link'
import { openPeek } from './peek'
import { pickedFlow, state, tileInfo } from './store'

const item = (label: string, icon: string, onClick: () => void, combo?: string) => ({
	label,
	icon,
	// Once the menu is gone and has given the focus back, so what opens now keeps it.
	onClick: () => void setTimeout(onClick),
	...(combo ? { slots: { suffix: () => h(KeyboardShortcut, { combo }) } } : {}),
})

export function openPrototype(key: string | null) {
	location.assign(prototypeUrl(tileInfo(key)?.path))
}
async function copyLink(key: string) {
	try {
		await navigator.clipboard.writeText(linkTo({ view: state.view, pick: pickedFlow.value?.id ?? '', at: key, panel: true }))
		toast.success('Link copied')
	} catch {
		toast.error('Could not copy the link')
	}
}

export const tileItems = (key: string): DropdownOptions => [
	item('Enlarge', 'lucide-maximize-2', () => openPeek(key), 'Space'),
	item('Open', 'lucide-arrow-up-right', () => openPrototype(key)),
	item('Copy link', 'lucide-link', () => copyLink(key)),
]
export const canvasItems = (): DropdownOptions => [item('Fit all', 'lucide-maximize', fitAll, '0')]
