<script setup lang="ts">
// A faded miniature of the page to come, behind a badge with the icon. Decoration: the words beside it say it all.
import type { Art } from './art'
defineProps<{ art: Art; icon: string }>()

const LINE = { fill: 'var(--surface-gray-4)' }
const SOFT = { fill: 'var(--surface-gray-3)' }
const TILE = { fill: 'var(--surface-gray-2)' }
const SHEET = { fill: 'var(--surface-base)', stroke: 'var(--outline-gray-2)' }
const RULE = { stroke: 'var(--outline-gray-1)' }
</script>

<template>
  <div aria-hidden="true" class="relative h-28 w-44">
    <svg class="size-full" fill="none" viewBox="0 0 176 112" style="mask-image: linear-gradient(#000 45%, transparent)">
      <template v-if="art === 'board'">
        <g v-for="(cards, column) in [[34, 26, 34], [26, 34], [34, 26]]" :key="column" :transform="`translate(${8.5 + column * 55} 0)`">
          <circle cx="4" cy="10" r="3" :style="LINE" /><rect x="11" y="7.5" width="22" height="5" rx="2.5" :style="LINE" />
          <g v-for="(height, card) in cards" :key="card" :transform="`translate(0 ${20 + cards.slice(0, card).reduce((sum, h) => sum + h + 6, 0)})`">
            <rect width="49" :height="height" rx="6" :style="SHEET" />
            <rect x="7" y="8" width="26" height="4" rx="2" :style="LINE" /><rect x="7" y="16" width="18" height="4" rx="2" :style="SOFT" />
          </g>
        </g>
      </template>

      <template v-else-if="art === 'cards'">
        <g v-for="n in 6" :key="n" :transform="`translate(${8.5 + ((n - 1) % 3) * 55} ${n > 3 ? 66.5 : 4.5})`">
          <rect width="49" height="56" rx="7" :style="SHEET" /><rect x="4" y="4" width="41" height="27" rx="4" :style="TILE" />
          <rect x="6" y="37" width="26" height="4" rx="2" :style="LINE" /><rect x="6" y="45" width="18" height="4" rx="2" :style="SOFT" />
        </g>
      </template>

      <template v-else-if="art === 'chat'">
        <rect x="70" y="6" width="98" height="26" rx="10" :style="TILE" /><rect x="80" y="13" width="66" height="4" rx="2" :style="LINE" /><rect x="80" y="21" width="44" height="4" rx="2" :style="LINE" />
        <circle cx="17" cy="52" r="8" :style="SOFT" /><rect x="31.5" y="40.5" width="92" height="34" rx="10" :style="SHEET" /><rect x="42" y="49" width="58" height="4" rx="2" :style="SOFT" /><rect x="42" y="57" width="68" height="4" rx="2" :style="SOFT" /><rect x="42" y="65" width="34" height="4" rx="2" :style="SOFT" />
        <rect x="96" y="84" width="72" height="22" rx="10" :style="TILE" />
      </template>

      <template v-else-if="art === 'document'">
        <rect x="52.5" y="12.5" width="90" height="120" rx="8" :style="SHEET" transform="rotate(5 97 72)" />
        <rect x="36.5" y="4.5" width="94" height="130" rx="8" :style="SHEET" />
        <rect x="48" y="17" width="42" height="6" rx="3" :style="LINE" />
        <rect v-for="(width, n) in [70, 64, 70, 48, 68, 60]" :key="n" x="48" :y="33 + n * 11" :width="width" height="4" rx="2" :style="SOFT" />
      </template>

      <template v-else>
        <rect x="8.5" y="4.5" width="159" height="130" rx="10" :style="SHEET" />
        <template v-if="art === 'calendar'">
          <rect x="18" y="13" width="34" height="5" rx="2.5" :style="LINE" /><circle cx="148" cy="15.5" r="2.5" :style="SOFT" /><circle cx="157" cy="15.5" r="2.5" :style="SOFT" />
          <path d="M9 26.5h158M9 54.5h158M9 82.5h158M40.5 27v84M72.5 27v84M104.5 27v84M136.5 27v84" :style="RULE" />
          <rect x="44" y="31" width="25" height="19" rx="4" :style="SOFT" /><rect x="108" y="31" width="25" height="19" rx="4" :style="TILE" /><rect x="12" y="59" width="25" height="19" rx="4" :style="TILE" /><rect x="140" y="59" width="24" height="19" rx="4" :style="SOFT" /><rect x="44" y="87" width="25" height="19" rx="4" :style="SOFT" />
        </template>
        <template v-else-if="art === 'chart'">
          <rect x="20" y="15" width="30" height="5" rx="2.5" :style="LINE" /><rect x="20" y="25" width="20" height="4" rx="2" :style="SOFT" />
          <path d="M20 45.5h136M20 66.5h136M20 87.5h136" :style="RULE" />
          <rect v-for="(top, n) in [70, 58, 64, 46, 52, 36, 42, 26]" :key="n" :x="22 + n * 17" :y="top" width="11" :height="112 - top" rx="3" :style="n % 2 ? SOFT : TILE" />
        </template>
        <template v-else-if="art === 'map'">
          <path d="M9 40 60 58 92 5M60 58l22 54M82 88l85-30M118 75 104 5" stroke-width="7" style="stroke: var(--surface-gray-3)" />
          <rect x="20" y="14" width="26" height="18" rx="4" :style="TILE" /><rect x="122" y="16" width="32" height="24" rx="4" :style="TILE" /><rect x="22" y="70" width="32" height="26" rx="4" :style="TILE" />
          <rect x="8.5" y="4.5" width="159" height="130" rx="10" style="stroke: var(--outline-gray-2)" />
        </template>
        <template v-else>
          <g v-for="(width, n) in [44, 58, 36, 50]" :key="n" :transform="`translate(0 ${5 + n * 27})`">
            <path v-if="n" d="M20 0h136" :style="RULE" />
            <circle cx="28" cy="13.5" r="7" :style="SOFT" /><rect x="43" y="7.5" :width="width" height="4" rx="2" :style="LINE" /><rect x="43" y="15.5" :width="width * 0.65" height="4" rx="2" :style="SOFT" />
            <rect x="134" y="9" width="22" height="9" rx="4.5" :style="TILE" />
          </g>
        </template>
      </template>
    </svg>
    <span class="absolute inset-0 m-auto grid size-10 place-items-center rounded-6 bg-surface-elevation-2 text-ink-gray-7" style="box-shadow: 0 0 0 1px var(--outline-elevation-2), 0 4px 12px rgb(0 0 0 / 0.12)">
      <span :class="icon" class="size-4.5" />
    </span>
  </div>
</template>
