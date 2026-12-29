<script setup lang="ts">
// What holds the Prototype's frame. In Desktop view it is the whole window, as the frame always was. In Phone view the
// frame is the device's screen at its exact CSS size, scaled to Fit the window or a fixed 100, 75 or 50 percent, with the
// frame (bezel, status bar, home bar) drawn around it when "Show frame" is on. The frame is never shortened: its height is
// the device's less the bars, and the page scrolls inside it. When the phone is taller than the window the backdrop
// scrolls. The iframe sits in the same place in both views, so switching never reloads the Prototype. Device and Zoom
// are the two labelled menus right of the phone (above it with no side room).
import { computed, h, nextTick, ref, watch } from 'vue'
import { useElementSize, useWindowSize } from '@vueuse/core'
import { Button, Dropdown } from 'frappe-ui'
import { DARK_RIM, DEVICES, deviceOf, flatRadius } from './devices'
import { page } from './frame'
import { shown as themeShown } from './theme'
import { ZOOMS, phone, setView, toFrameRect, view } from './view'
import { menuBind } from '../shared/menus'

const emit = defineEmits<{ moved: [] }>()
const device = computed(() => deviceOf(view.device) ?? DEVICES[1])
const { width: vw, height: vh } = useWindowSize()
const scroller = ref<HTMLElement | null>(null)
const triggers = ref<HTMLElement | null>(null)
const { width: cw, height: ch } = useElementSize(scroller, { width: 0, height: 0 })
const { width: tw } = useElementSize(triggers, { width: 0, height: 0 }, { box: 'border-box' })

const GAP = 16
const PAD = 12
const TOP_NARROW = 80
const wide = computed(() => vw.value >= 720)
const padTop = computed(() => (wide.value ? PAD : TOP_NARROW))

const frame = computed(() => view.frame)
const spec = computed(() => device.value.bezel)
const bodyW = computed(() => device.value.w + (frame.value ? spec.value.side * 2 : 0))
const bodyH = computed(() => device.value.h + (frame.value ? spec.value.top + spec.value.bottom : 0))
const availW = computed(() => vw.value - PAD * 2 - (wide.value ? tw.value + GAP : 0))
const availH = computed(() => vh.value - padTop.value - PAD)
const fitScale = computed(() => Math.min(1, availW.value / bodyW.value, availH.value / bodyH.value))
const scale = computed(() => (view.zoom === 'fit' ? fitScale.value : Number(view.zoom) / 100))
const fits = computed(() => fitScale.value > 0.995)
const boxW = computed(() => bodyW.value * scale.value)
const boxH = computed(() => bodyH.value * scale.value)

const screenRadius = computed(() => (frame.value ? device.value.radius : flatRadius(device.value)))
const bodyRadius = computed(() => device.value.bodyRadius)
const isSE = computed(() => device.value.kind === 'se')
// The status bar's text is centred on the camera cutout (the SE has none: the middle of its 20pt bar). On an iPhone the
// time and the icons each take the ear either side of the Dynamic Island.
const statusMid = computed(() => (device.value.cutout ? device.value.cutout.top + device.value.cutout.h / 2 : device.value.status / 2))
const ear = computed(() => (device.value.kind === 'iphone' && device.value.cutout ? { width: `${(device.value.w - device.value.cutout.w) / 2}px` } : {}))
const inset = computed(() => (frame.value ? { top: device.value.status, bottom: device.value.bar } : { top: 0, bottom: 0 }))

// The frame draws the status bar and the home bar outside the page, so a dialog's backdrop stops at them. Each wears the
// backdrop's tint while one is open, as on a screen that is one piece. A bar next to a panel that runs into it, such as
// a sheet over the home bar, is part of the panel and keeps its colour.
// Read when the page says where its panels are, not again as the backdrop scrolls or the zoom changes: neither moves a
// panel on the screen.
const runsInto = ref({ top: false, bottom: false })
watch(
	() => page.layers,
	(layers) => {
		const full = layers.map(toFrameRect).filter((r) => r.x <= 1 && r.x + r.w >= page.vw - 1)
		runsInto.value = { top: full.some((r) => r.y <= 1), bottom: full.some((r) => r.y + r.h >= page.vh - 1) }
	},
)
const barTint = (edge: 'top' | 'bottom') => (runsInto.value[edge] ? '' : page.backdrop)

// Where the menus sit: right of the phone, level with the top of its screen; centred above it with no side room. They
// are placed for the phone at rest, so they stay put while the backdrop scrolls.
const place = computed(() => {
	if (!wide.value) return { left: `${(cw.value - tw.value) / 2}px`, top: `${PAD}px` }
	const group = boxW.value + GAP + tw.value
	const left = Math.min((cw.value - group) / 2 + boxW.value + GAP, cw.value - tw.value - PAD)
	const phoneTop = padTop.value + Math.max(0, (ch.value - padTop.value - PAD - boxH.value) / 2)
	return { left: `${Math.max(PAD, left)}px`, top: `${phoneTop + (frame.value ? spec.value.top * scale.value : 0)}px` }
})

// Desktop view: every layer is the whole window, nothing scaled, so the frame is where it always was.
const FULL = { position: 'absolute', inset: '0' } as const
const rowStyle = computed(() =>
	phone.value
		? { paddingTop: `${padTop.value}px`, paddingBottom: `${PAD}px`, paddingInline: `${PAD}px` }
		: { height: '100%' },
)
const boxStyle = computed(() => (phone.value ? { width: `${boxW.value}px`, height: `${boxH.value}px` } : { ...FULL, position: 'relative', width: '100%', height: '100%' }))
const bodyStyle = computed(() =>
	phone.value
		? {
				position: 'absolute',
				left: '0',
				top: '0',
				transformOrigin: 'top left',
				width: `${bodyW.value}px`,
				height: `${bodyH.value}px`,
				transform: `scale(${scale.value})`,
				borderRadius: frame.value ? `${bodyRadius.value}px` : '0',
			}
		: FULL,
)
// The metal rim: a sheen from light to dark round the body with a thin darker outer edge; the black glass sits inside it.
// The rim in the shown theme: the phone's own in light, the one dark frame in dark.
const rim = computed(() => (themeShown.value === 'dark' ? { ...device.value.rim, ...DARK_RIM } : { ...device.value.rim, button: '' }))
const rimStyle = computed(() => {
	const r = rim.value
	const mid = `color-mix(in srgb, ${r.light} 45%, ${r.dark})`
	return {
		borderRadius: `${bodyRadius.value}px`,
		background: `linear-gradient(145deg, ${mid} 0%, ${r.dark} 45%, ${mid} 70%, ${r.dark} 100%)`,
		// From the outside: a thin dark edge, the metal's bright band, then the darker inner chamfer the art fades to black in.
		boxShadow: `inset 0 0 0 1px ${r.edge}, inset 0 0 0 ${(r.w * 0.6).toFixed(2)}px color-mix(in srgb, ${r.light} 65%, transparent)`,
	}
})
const glassStyle = computed(() => {
	const r = rim.value
	return { inset: `${r.w}px`, borderRadius: `${Math.max(0, bodyRadius.value - r.w)}px`, boxShadow: `inset 0 0 0 1px ${r.button ? r.dark : r.edge}` }
})
const screenStyle = computed(() =>
	phone.value
		? {
				position: 'absolute',
				left: `${frame.value ? spec.value.side : 0}px`,
				top: `${frame.value ? spec.value.top : 0}px`,
				width: `${device.value.w}px`,
				height: `${device.value.h}px`,
				borderRadius: `${screenRadius.value}px`,
			}
		: FULL,
)
const pageStyle = computed(() => (phone.value ? { position: 'absolute', left: '0', right: '0', top: `${inset.value.top}px`, bottom: `${inset.value.bottom}px` } : FULL))

// Where the frame's screen sits moves with any of these; the shell maps the frame's rects from where it is (view.ts).
watch([phone, boxW, boxH, tw, cw, ch, padTop, wide, frame, () => view.device], () => nextTick(() => emit('moved')), { flush: 'post' })

const check = (on: boolean) => h('span', { class: ['size-4 shrink-0 text-ink-gray-7', on ? 'lucide-check' : ''], 'aria-hidden': 'true' })
// Two groups of phones, each row with a check when selected and its size muted on the right, then the frame switch.
const deviceMenu = computed(() => [
	...(['iPhone', 'Android'] as const).map((g) => ({
		group: g,
		options: DEVICES.filter((d) => d.group === g).map((d) => ({
			label: d.name,
			selected: d.id === view.device,
			slots: {
				prefix: () => check(d.id === view.device),
				suffix: () => h('span', { class: 'pl-4 text-sm text-ink-gray-5 tabular-nums' }, `${d.w}\u00d7${d.h}`),
			},
			onClick: () => setView(d.id),
		})),
	})),
	{ group: '', options: [{ label: 'Show frame', switch: true as const, switchValue: view.frame, onClick: (v: boolean) => setView(view.device, v) }] },
])

// Zoom: Fit to window, then fixed sizes.
const zoomLabel = computed(() => (view.zoom !== 'fit' ? `${view.zoom}%` : fits.value ? '100%' : `Fit (${Math.round(fitScale.value * 100)}%)`))
const zoomMenu = computed(() =>
	[{ value: 'fit', label: 'Fit to window' }, ...ZOOMS.map((z) => ({ value: z, label: `${z}%` }))].map((o) => ({
		label: o.label,
		selected: view.zoom === o.value,
		slots: { prefix: () => check(view.zoom === o.value) },
		onClick: () => setView(view.device, view.frame, o.value),
	})),
)
</script>

<template>
	<div data-phone-stage class="fixed inset-0" :class="phone ? 'bg-surface-gray-2' : ''">
		<div ref="scroller" class="absolute inset-0" :class="phone ? 'overflow-auto' : 'overflow-hidden'">
			<div :class="phone ? 'flex min-h-full min-w-max items-center justify-center' : ''" :style="rowStyle">
				<div class="relative shrink-0" :style="boxStyle">
					<div :style="bodyStyle">
						<template v-if="phone && frame">
							<!-- Side buttons first, so the rim covers where they tuck in; then the metal rim and the black glass inside it. -->
							<span
								v-for="(b, i) in device.buttons"
								:key="i"
								class="absolute rounded-[1.5px]"
								:style="{ [b.side]: `${-device.buttonDepth}px`, top: `${b.top}px`, height: `${b.h}px`, width: `${device.buttonDepth + 2}px`, background: rim.button || `color-mix(in srgb, ${rim.light} 70%, ${rim.dark})`, boxShadow: `inset 0 0 0 0.5px ${rim.button ? rim.dark : rim.edge}` }"
								aria-hidden="true"
							/>
							<div class="absolute inset-0 shadow-xl" :style="rimStyle" aria-hidden="true" />
							<div class="absolute bg-black" :style="glassStyle" aria-hidden="true" />
						</template>
						<template v-if="phone && frame && isSE">
							<!-- The SE's front glass is black in both themes. Earpiece centred, camera to its left, Home button centred
							     in the bottom bezel. Sizes are Apple's millimetres at 6.42 px per mm (see devices.ts). -->
							<span class="absolute left-1/2 -translate-x-1/2 rounded-full bg-surface-gray-7" :style="{ top: '50px', width: '64px', height: '9px' }" aria-hidden="true" />
							<span class="absolute left-1/2 rounded-full bg-surface-gray-7" :style="{ top: '49px', width: '12px', height: '12px', marginLeft: '-86px' }" aria-hidden="true" />
							<span class="absolute left-1/2 -translate-x-1/2 rounded-full border-2 border-outline-gray-4" :style="{ bottom: '20px', width: '70px', height: '70px' }" aria-hidden="true" />
						</template>

						<div :class="phone ? 'overflow-hidden bg-surface-base' + (frame ? '' : ' border border-outline-gray-2 shadow-sm') : ''" :style="screenStyle">
							<div :style="pageStyle">
								<slot />
							</div>

							<template v-if="phone && frame">
								<div class="pointer-events-none absolute inset-x-0 top-0 bg-surface-base text-ink-gray-9" :style="{ height: `${device.status}px` }" aria-hidden="true">
									<div class="absolute inset-x-0 flex h-5 items-center justify-between" :class="device.kind === 'iphone' ? '' : 'px-6'" :style="{ top: `${statusMid - 10}px` }">
										<span class="flex justify-center text-base-medium tabular-nums" :style="ear">9:41</span>
										<span class="flex items-center justify-center gap-1.5" :style="ear">
											<span class="lucide-signal size-4" />
											<span class="lucide-wifi size-4" />
											<span class="lucide-battery-full size-4" />
										</span>
									</div>
									<div class="absolute inset-0 transition-colors duration-150 ease-out motion-reduce:transition-none" :style="{ backgroundColor: barTint('top') || 'transparent' }" data-bar-tint="top" />
								</div>
								<span
									v-if="device.cutout"
									class="absolute left-1/2 -translate-x-1/2 rounded-full bg-black"
									:style="{ top: `${device.cutout.top}px`, width: `${device.cutout.w}px`, height: `${device.cutout.h}px` }"
									aria-hidden="true"
								/>

								<div v-if="device.bar" class="pointer-events-none absolute inset-x-0 bottom-0 flex items-end justify-center bg-surface-base pb-2" :style="{ height: `${device.bar}px` }" aria-hidden="true">
									<span class="rounded-full bg-surface-gray-9" :class="device.kind === 'iphone' ? 'h-[5px] w-[134px]' : 'h-1 w-[108px]'" />
									<div class="absolute inset-0 transition-colors duration-150 ease-out motion-reduce:transition-none" :style="{ backgroundColor: barTint('bottom') || 'transparent' }" data-bar-tint="bottom" />
								</div>
							</template>
						</div>
					</div>
				</div>
				<!-- Room for the menus beside the phone, so the two are centred together. -->
				<div v-if="phone && wide" class="shrink-0" :style="{ width: `${GAP + tw}px` }" aria-hidden="true" />
			</div>
		</div>

		<!-- The device and zoom menus: they do not scroll with the backdrop. Labelled and stacked, both as wide as the
		     wider one. With no side room they sit side by side above the phone. -->
		<div v-if="phone" ref="triggers" class="absolute z-10 gap-3" :class="wide ? 'grid' : 'flex'" :style="place">
			<div class="flex flex-col gap-1.5">
				<span class="text-sm text-ink-gray-5">Device</span>
				<div class="rounded-5 border border-outline-gray-1 bg-surface-base p-0">
					<Dropdown v-bind="menuBind('phone:device')" :options="deviceMenu" side="bottom" align="start">
						<Button class="w-full !justify-between" variant="ghost" :label="device.name" icon-right="lucide-chevron-down" aria-label="Device" />
					</Dropdown>
				</div>
			</div>
			<div class="flex flex-col gap-1.5">
				<span class="text-sm text-ink-gray-5">Zoom</span>
				<div class="rounded-5 border border-outline-gray-1 bg-surface-base p-0">
					<Dropdown v-bind="menuBind('phone:zoom')" :options="zoomMenu" side="bottom" align="start">
						<Button class="w-full !justify-between" variant="ghost" :label="zoomLabel" icon-right="lucide-chevron-down" aria-label="Zoom" />
					</Dropdown>
				</div>
			</div>
		</div>
	</div>
</template>
