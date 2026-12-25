<script setup lang="ts">
// A flow on the canvas: its main path in one straight row, and a row under it for each other path of a decision. Every step
// has the same slots (the screen it is on, its name, the page and a note), in the canvas's own text sizes (--title, --body,
// --small). The room they take is worked out in flow.ts and set by the camera: --above a tile, --below it, and --pitch from
// one row to the next. Zoomed out the words go in two steps, all at once: first everything but the names, then the names.
import { computed, ref } from 'vue'
import { sharp, tabStop, view } from './camera'
import { BRANCH, ROW_GAP, TX, stepName } from './flow'
import { tileRadius, type Layout } from './layout'
import { model, state, stepPic, width, inset, type MapFlow } from './store'
import Pic from './Pic.vue'
import ProblemMark from './ProblemMark.vue'
import TileEdge from './TileEdge.vue'
import TruncText from './TruncText.vue'

const props = defineProps<{ flow: MapFlow; layout: Layout }>()

const geo = computed(() => props.layout.flow!)
const level = computed(() => view.flowLevel)
const body = (i: number) => props.layout.tiles.get(`step-${i}`)!.body
const right = (i: number) => body(i).x + geo.value.tw
const MID = computed(() => geo.value.th / 2)
const radius = computed(() => tileRadius(geo.value.tw))
const rows = computed(() => Array.from({ length: geo.value.rowCount }, (_, r) => props.flow.steps.map((step, i) => ({ step, i })).filter(({ i }) => props.flow.shape.rows[i] === r)))
const focused = ref<number | null>(null)

// ---- Sizes, as sums of the canvas's text sizes. `px`: a size on screen, whatever the zoom.
const px = (n: number) => `calc(var(--inv) * ${n}px)`
const sum = (...parts: string[]) => `calc(${parts.join(' + ')})`
const small = (n: number) => `calc(var(--small) * ${n})`
const gap = `calc(var(--body) * ${TX.gap})`
const rowTop = (r: number) => `calc(${r} * var(--pitch))`
const text = { fontSize: 'var(--small)', lineHeight: TX.line }
const line = { strokeWidth: px(1) }
// A name may run on over the gap after its tile, up to 12px short of the next one.
const nameW = computed(() => `calc(${geo.value.tw + geo.value.gap}px - var(--inv) * 12px)`)
// The arrows end 10 before a tile and start 8 after one.
const [AFTER, BEFORE] = [8, 10]

// ---- The screen of each run of steps, named once above it. A path starts on the screen of the step it leaves.
const heads = computed(() =>
	rows.value.map((row, r) => {
		const out: { i: number; name: string; path: string; w: number }[] = []
		const from = props.flow.shape.decisions.find((d) => d.paths.some((p) => p.row === r))
		let screen = from ? props.flow.steps[from.after].screen : ''
		for (const { step, i } of row) {
			const last = out[out.length - 1]
			if (step.screen !== screen) out.push({ i, name: model.value.screens.get(step.screen)?.name ?? '', path: step.path, w: geo.value.tw })
			else if (last) last.w = right(i) - body(last.i).x
			screen = step.screen
		}
		return out.filter((h) => h.name)
	}),
)

// ---- The arrows between the steps of a row, with what is done over each. After a step with a decision its box is there.
const arrows = computed(() =>
	rows.value.map((row) =>
		row.slice(0, -1).flatMap(({ i }, n) => {
			const to = row[n + 1]
			if (props.flow.shape.decisions.some((d) => d.after === i)) return []
			return { i, from: right(i) + AFTER, to: body(to.i).x - BEFORE, text: to.step.label }
		}),
	),
)
const decisions = computed(() =>
	geo.value.decisions.map((d) => {
		const left = right(d.after) + AFTER
		const goesOn = d.after + 1 < props.flow.shape.main
		return { ...d, left, goesOn, width: (goesOn ? body(d.after + 1).x - BEFORE : d.x + d.boxW / 2) - left }
	}),
)

// ---- What leaves a decision: down from its box to the row of its path, round a corner and along to the first step. A path
// that goes back climbs from its last step into the right end of its target's underside.
const LOOP_IN = 14
const { r: R } = BRANCH
const branches = computed(() =>
	geo.value.decisions.flatMap((d) =>
		d.paths.map((p) => {
			const y = MID.value
			const loop = p.back === undefined ? null : right(p.back) - LOOP_IN
			const down = `M${d.x} ${y - R}Q${d.x} ${y} `
			const up = (x: number, dir: number) => `H${x - dir * R}Q${x} ${y} ${x} ${y - R}`
			const way = loop !== null && loop < d.x ? -1 : 1
			const end = p.count ? right(p.from + p.count - 1) : 0
			const ahead = loop !== null && loop - R > end + AFTER
			return {
				...p,
				x: d.x,
				loop,
				out: p.count ? `${down}${d.x + R} ${y}H${body(p.from).x - BEFORE}` : loop !== null ? `${down}${d.x + way * R} ${y}${up(loop, way)}` : '',
				home: p.count && ahead ? `M${end + AFTER} ${y}${up(loop!, 1)}` : '',
				// Its own steps are in the way: from under the last one it goes back below them.
				under: p.count && loop !== null && !ahead ? { x: loop, w: end - LOOP_IN - loop } : null,
				to: p.back === undefined ? '' : `${p.back > d.after ? 'On' : 'Back'} to ${p.back + 1}`,
			}
		}),
	),
)
// How far under the words of a row its way back runs.
const UNDER = 18
// The words under a tile stop short of a line that ends or starts there.
const underW = (i: number) => geo.value.tw - (branches.value.some((b) => b.back === i || (b.under && i === b.from + b.count - 1)) ? LOOP_IN * 2 + 8 : 0)
// The arrow of a way back stops just under its target.
const tipY = computed(() => sum(`${geo.value.th}px`, px(7)))
// A label on a line: no wider than a tile (272px).
const pill = 'pointer-events-none absolute z-[1] max-w-[272px] -translate-x-1/2 -translate-y-1/2 truncate rounded-[0.35em] bg-[var(--canvas)] px-[0.5em] text-ink-gray-5'
</script>

<template>
	<!-- What flow this is and what it is for: there at any zoom, over the first step. -->
	<div
		class="absolute"
		:style="{
			left: `${geo.x}px`,
			top: `calc(-1 * var(--above) - var(--body) * ${TX.titleToRow})`,
			transform: 'translateY(-100%)',
			width: px(Math.min(13 * TX.goalWidth, Math.max(120, width - inset - 64))),
		}"
	>
		<TruncText :text="flow.name" class="font-semibold text-ink-gray-9" :style="{ fontSize: 'var(--title)', lineHeight: TX.titleLine }" />
		<TruncText v-if="flow.goal" :lines="2" :text="flow.goal" class="text-ink-gray-6" :style="{ fontSize: px(13), lineHeight: TX.line, marginTop: px(13 * TX.titleGap) }" />
	</div>

	<!-- The parts of a line whose length changes with the words are elements, and the rest is drawn. -->
	<template v-for="b in branches" :key="b.row">
		<div
			class="pointer-events-none absolute bg-current text-ink-gray-4"
			:style="{ left: sum(`${b.x}px`, px(-0.5)), top: sum(`${MID}px`, small(1)), width: px(1), height: `calc(${b.row} * var(--pitch) - ${R}px - var(--small))` }"
		/>
		<div v-if="level && b.label && b.count" :class="pill" :style="{ ...text, maxWidth: level === 2 ? undefined : px(150), left: `${b.x}px`, top: `calc(${b.row} * var(--pitch) - var(--above) - ${ROW_GAP / 2}px)` }">
			{{ b.label }}
		</div>
		<template v-if="b.loop !== null">
			<div
				class="pointer-events-none absolute bg-current text-ink-gray-4"
				:style="{ left: sum(`${b.loop}px`, px(-0.5)), top: sum(tipY, px(5)), width: px(1), height: `calc(${b.row} * var(--pitch) + ${b.under ? geo.th : MID - R}px - ${tipY} - ${px(5)})` }"
			/>
			<div
				v-if="b.under"
				class="pointer-events-none absolute border-current text-ink-gray-4"
				:style="{
					left: sum(`${b.under.x}px`, px(-0.5)),
					top: sum(rowTop(b.row), `${geo.th}px`),
					width: sum(`${b.under.w}px`, px(1)),
					height: `calc(var(--below) + ${UNDER}px)`,
					borderStyle: 'solid',
					borderWidth: `0 ${px(1)} ${px(1)}`,
					borderRadius: `0 0 ${R}px ${R}px`,
				}"
			/>
			<svg class="pointer-events-none absolute -rotate-90 text-ink-gray-4" viewBox="0 0 10 10" :style="{ left: sum(`${b.loop}px`, px(-2.5)), top: tipY, width: px(5), height: px(5) }" aria-hidden="true">
				<path d="M0 0L10 5L0 10z" fill="currentColor" />
			</svg>
			<div v-if="level === 2 && b.count" :class="pill" :style="{ ...text, left: `${b.loop}px`, top: sum(`${geo.th + ROW_GAP / 2}px`, 'var(--below)') }">{{ b.to }}</div>
		</template>
	</template>

	<div v-for="(row, r) in rows" :key="r" class="absolute left-0 size-0" :style="{ top: rowTop(r) }">
		<svg class="pointer-events-none absolute left-0 top-0 overflow-visible text-ink-gray-4" width="1" height="1" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
			<defs v-if="!r">
				<marker id="map-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="currentColor" stroke="none" /></marker>
			</defs>
			<path v-for="a in arrows[r]" :key="a.i" :d="`M${a.from} ${MID}H${a.to}`" marker-end="url(#map-arrow)" :style="line" />
			<template v-for="b in branches.filter((x) => x.row === r)" :key="b.row">
				<path :d="b.out" :marker-end="b.count ? 'url(#map-arrow)' : undefined" :style="line" />
				<path v-if="b.home" :d="b.home" :style="line" />
			</template>
		</svg>

		<template v-if="level === 2">
			<div
				v-for="h in heads[r]"
				:key="h.i"
				class="pointer-events-none absolute flex min-w-0 items-start gap-[0.6em] border-outline-gray-2"
				:style="{ ...text, left: `${body(h.i).x}px`, top: 'calc(-1 * var(--above))', width: `${h.w}px`, height: small(TX.line + TX.screenPad), borderBottomStyle: 'solid', borderBottomWidth: px(1) }"
			>
				<span class="max-w-[70%] shrink-0 truncate text-ink-gray-6">{{ h.name }}</span>
				<span class="min-w-0 truncate font-mono text-ink-gray-4">{{ h.path }}</span>
			</div>
			<div v-for="a in arrows[r]" :key="a.i" class="absolute flex justify-center" :style="{ ...text, left: `${a.from + 4}px`, top: `calc(${MID}px - var(--small) * ${TX.line + 0.35})`, width: `${a.to - a.from - 6}px` }">
				<TruncText v-if="a.text" :text="a.text" class="min-w-0 text-ink-gray-5" />
			</div>
			<!-- A way back with no steps has its label on the line. -->
			<template v-for="b in branches.filter((x) => x.row === r && !x.count && x.label)" :key="b.row">
				<div :class="pill" :style="{ ...text, left: `${b.loop === null ? b.x : (b.x + b.loop) / 2}px`, top: `${MID}px` }">{{ b.label }}</div>
			</template>
		</template>

		<!-- A decision: the question in a box on the line, and the way on with its label. Further out, where only names are
		left, it keeps its words and is cut to the room there is, and at the smallest it is a small diamond, so the path still visibly forks there. -->
		<template v-if="!r">
			<div
				v-for="d in decisions"
				:key="d.after"
				class="absolute flex items-center text-ink-gray-4"
				:style="{ ...text, left: `${d.left}px`, top: `${MID}px`, width: `${d.width}px`, height: small(2), transform: 'translateY(-50%)' }"
			>
				<template v-for="side in d.goesOn ? ['in', 'out'] : ['in']" :key="side">
					<div class="relative h-full min-w-0 flex-1" :class="side === 'in' ? 'order-1' : 'order-3'">
						<div class="absolute inset-x-0 top-1/2 bg-current" :style="{ height: px(1) }" />
						<svg class="absolute right-0 top-1/2 -translate-y-1/2" viewBox="0 0 10 10" :style="{ width: px(5), height: px(5) }" aria-hidden="true"><path d="M0 0L10 5L0 10z" fill="currentColor" /></svg>
						<div v-if="level && side === 'out' && d.first" class="map-way absolute inset-x-0 bottom-[calc(50%+0.35em)]"><TruncText :text="d.first" class="text-center text-ink-gray-5" /></div>
					</div>
				</template>
				<div v-if="!level" class="order-2 shrink-0 rotate-45 border-outline-gray-5 bg-surface-base" :style="{ borderStyle: 'solid', borderWidth: px(1), width: px(9), height: px(9), margin: `0 ${px(2)}` }" />
				<div
					v-else
					class="order-2 h-full shrink-0 rounded-[0.6em] border-outline-gray-3 bg-surface-base px-[0.9em] text-center font-medium text-ink-gray-9"
					:style="{ borderStyle: 'solid', borderWidth: px(1), maxWidth: level === 2 ? `${d.boxW * 1.3}px` : `calc(100% - ${px(d.goesOn ? 104 : 48)})`, lineHeight: small(2) }"
				>
					<TruncText :text="d.question" />
				</div>
			</div>
		</template>

		<div
			v-for="{ step, i } in row"
			:key="i"
			:data-tile-id="`step-${i}`"
			role="button"
			:tabindex="tabStop === `step-${i}` ? 0 : -1"
			:aria-label="stepName(flow.shape, flow.steps, i)"
			:aria-pressed="state.selected === `step-${i}`"
			class="group absolute top-0 cursor-pointer outline-none"
			:style="{ left: `${body(i).x}px`, width: `${geo.tw}px`, height: `${geo.th}px` }"
			@focus="focused = ($event.target as HTMLElement).matches(':focus-visible') ? i : null"
			@blur="focused = null"
		>
			<!-- With only the names left, a name takes two lines. -->
			<div v-if="level" class="absolute left-0 flex items-center gap-[0.35em]" :style="{ bottom: sum('100%', gap), width: nameW, fontSize: 'var(--body)', lineHeight: TX.line }">
				<TruncText v-if="level === 2" :prefix="`${flow.shape.nos[i]} · `" :text="step.name" class="min-w-0 font-medium text-ink-gray-9" />
				<span v-else class="line-clamp-2 min-w-0 text-balance font-medium text-ink-gray-9"><span class="text-ink-gray-5">{{ flow.shape.nos[i] }} · </span>{{ step.name }}</span>
				<ProblemMark v-if="step.problem" :problem="step.problem" />
			</div>
			<div data-page class="map-still absolute inset-0 overflow-hidden" :style="{ borderRadius: `${radius}px` }">
				<Pic :pic="stepPic(flow.id, i)" :name="step.name" :problem="step.problem" :sharp="sharp.has(`step-${i}`)" />
			</div>
			<TileEdge :on="state.selected === `step-${i}` || focused === i" :r="radius" />
			<TruncText v-if="level === 2 && step.note" :lines="2" :text="step.note" class="absolute left-0 text-ink-gray-5" :style="{ ...text, top: sum('100%', small(TX.noteGap)), width: `${underW(i)}px` }" />
		</div>
	</div>
</template>

<style>
/* The words on the way on go when there is no room for one. */
.map-way {
	container-type: inline-size;
}
@container (max-width: 4em) {
	.map-way > * {
		visibility: hidden;
	}
}
</style>
