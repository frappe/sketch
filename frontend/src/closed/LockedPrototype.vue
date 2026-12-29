<!-- A faded prototype window behind a lock. Decoration: the page says it in words. -->
<template>
  <div aria-hidden="true" class="relative aspect-[176/112] w-44">
    <svg class="size-full" fill="none" viewBox="0 0 176 112">
      <defs>
        <linearGradient id="fade" x1="0" x2="0" y1="0" y2="1">
          <stop offset=".45" stop-color="#fff" />
          <stop offset="1" stop-color="#fff" stop-opacity="0" />
        </linearGradient>
        <mask id="faded"><rect fill="url(#fade)" height="112" width="176" /></mask>
      </defs>
      <g mask="url(#faded)">
        <rect
          height="130"
          rx="10"
          style="fill: var(--surface-base); stroke: var(--outline-gray-2)"
          width="159"
          x="8.5"
          y="4.5"
        />
        <path d="M9 22.5h158" style="stroke: var(--outline-gray-1)" />
        <g style="fill: var(--surface-gray-4)">
          <circle cx="19" cy="13.5" r="2" />
          <circle cx="26" cy="13.5" r="2" />
          <circle cx="33" cy="13.5" r="2" />
          <rect height="5" rx="2.5" width="28" x="18" y="32" />
        </g>
        <g style="fill: var(--surface-gray-3)">
          <rect height="5" rx="2.5" width="22" x="18" y="43" />
          <rect height="5" rx="2.5" width="25" x="18" y="54" />
          <rect height="5" rx="2.5" width="20" x="18" y="65" />
        </g>
        <g style="fill: var(--surface-gray-2)">
          <rect height="34" rx="5" width="46" x="58" y="32" />
          <rect height="34" rx="5" width="46" x="111" y="32" />
          <rect height="30" rx="5" width="99" x="58" y="73" />
        </g>
      </g>
    </svg>
    <span
      class="absolute left-1/2 top-1/2 grid size-10 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-[12px] bg-surface-elevation-2 text-ink-gray-7"
      style="box-shadow: 0 0 0 1px var(--outline-elevation-2), 0 4px 12px rgb(0 0 0 / 0.12)"
    >
      <span class="lucide-lock size-[18px]" />
    </span>
  </div>
</template>
