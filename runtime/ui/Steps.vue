<script setup lang="ts">
// Where someone is in a set order: a form in parts, an application, an order on its way. `at` is the step they are
// on, counted from 0; past the last one, everything is done.
defineProps<{ items: { label: string; text?: string }[]; at: number }>()
</script>

<template>
  <div>
    <ol class="flex" aria-label="Steps">
      <li v-for="(s, i) in items" :key="s.label" class="relative min-w-0 flex-1 pe-3 last:flex-none last:pe-0" :aria-current="i === at ? 'step' : undefined">
        <span v-if="i < items.length - 1" class="absolute start-8 end-2 top-3 h-px" :class="i < at ? 'bg-surface-gray-10' : 'bg-[var(--outline-gray-2)]'" aria-hidden="true" />
        <span class="grid size-6 place-items-center rounded-full text-sm-medium tabular-nums" :class="i < at ? 'bg-surface-gray-10 text-ink-base' : i === at ? 'border-[1.5px] border-outline-gray-5 text-ink-gray-9' : 'bg-surface-gray-2 text-ink-gray-5'">
          <span v-if="i < at" class="lucide-check size-3.5" aria-hidden="true" /><template v-else>{{ i + 1 }}</template>
        </span>
        <p class="mt-2.5 text-base max-sm:sr-only" :class="[i <= at ? 'text-ink-gray-9' : 'text-ink-gray-5', i === at && 'font-medium']">{{ s.label }}</p>
        <p v-if="s.text" class="mt-1 text-p-sm text-ink-gray-5 max-sm:hidden">{{ s.text }}</p>
      </li>
    </ol>
    <!-- A phone names only the step they are on: five names side by side would all be cut. -->
    <p v-if="items[at]" class="mt-3 text-base-medium text-ink-gray-9 sm:hidden" aria-hidden="true">{{ items[at].label }}<span class="ms-1.5 font-normal text-ink-gray-5">Step {{ at + 1 }} of {{ items.length }}</span></p>
  </div>
</template>
