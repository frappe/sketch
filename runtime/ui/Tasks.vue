<script setup lang="ts">
// Things to tick off: a round check, the task, when it is due and who it is about. Ticking one strikes it through.
// Goes in a Panel with `flush`.
import { ref } from 'vue'
import { day } from './formats'
import Mark from './Mark.vue'
import Priority from './Priority.vue'
type Task = { id?: string | number; title: string; sub?: string; due?: string; late?: boolean; person?: string; company?: string; priority?: string; done?: boolean }
const props = defineProps<{ items: Task[] }>()
const emit = defineEmits<{ toggle: [item: Task, done: boolean] }>()
const done = ref(new Set(props.items.filter((t) => t.done).map((t) => t.id ?? t.title)))
const isDone = (t: Task) => done.value.has(t.id ?? t.title)
function toggle(t: Task) {
  const next = new Set(done.value), key = t.id ?? t.title
  next.has(key) ? next.delete(key) : next.add(key)
  done.value = next
  emit('toggle', t, next.has(key))
}
</script>

<template>
  <ul data-tasks class="px-3 pb-2">
    <li v-for="t in items" :key="t.id ?? t.title" class="flex items-center gap-3 border-t border-outline-gray-1" :class="t.sub ? 'min-h-14' : 'min-h-11'">
      <button type="button" role="checkbox" :aria-checked="isDone(t)" :aria-label="t.title" class="-m-2 grid shrink-0 place-items-center p-2" @click="toggle(t)">
        <span class="grid size-4 place-items-center rounded-full border transition-colors" :class="isDone(t) ? 'border-transparent bg-surface-green-7 text-ink-base' : 'border-outline-gray-4 hover:border-outline-gray-5'"><span v-if="isDone(t)" class="lucide-check size-3" aria-hidden="true" /></span>
      </button>
      <span class="min-w-0 flex-1">
        <span class="block truncate text-base transition-colors" :class="isDone(t) ? 'text-ink-gray-5 line-through' : 'text-ink-gray-9'">{{ t.title }}</span>
        <span v-if="t.sub" class="mt-1 block truncate text-sm text-ink-gray-5">{{ t.sub }}</span>
      </span>
      <Priority v-if="t.priority" data-priority :label="t.priority" class="w-5 shrink-0" icon-only />
      <span v-if="t.due" class="w-16 shrink-0 text-end text-base tabular-nums" :class="t.late && !isDone(t) ? 'text-ink-red-6' : 'text-ink-gray-6'">{{ day(t.due) }}</span>
      <span v-if="t.person || t.company" data-who class="flex w-32 shrink-0 items-center gap-2 max-sm:w-auto"><Mark :person="t.person" :company="t.company" size="sm" /><span class="truncate text-base text-ink-gray-7 max-sm:hidden">{{ t.person ?? t.company }}</span></span>
    </li>
  </ul>
</template>
