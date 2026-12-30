<script setup lang="ts">
// Things to tick off: a Checkbox, the task, when it is due and who it is about. Ticking one strikes it through.
// Goes in a Panel with `flush`.
import { ref, watch } from 'vue'
import { Checkbox } from 'frappe-ui'
import { day } from './formats'
import Mark from './Mark.vue'
import Priority from './Priority.vue'
import { useGround } from './surfaces'
type Task = { id?: string | number; title: string; sub?: string; due?: string; late?: boolean; person?: string; company?: string; priority?: string; done?: boolean }
const props = defineProps<{ items: Task[] }>()
// Inside a card, space parts the tasks, as it does in Rows.
const ground = useGround()
const emit = defineEmits<{ toggle: [item: Task, done: boolean] }>()
const idOf = (t: Task) => t.id ?? t.title
const done = ref(new Set<string | number>())
// A task's own `done` counts when it is new or has changed. Otherwise a tick stays: a page often builds its list again.
watch(() => new Map(props.items.map((t) => [idOf(t), !!t.done])), (now, before) => {
  done.value = new Set([...now].filter(([id, is]) => (before?.get(id) === is ? done.value.has(id) : is)).map(([id]) => id))
}, { immediate: true })
const isDone = (t: Task) => done.value.has(idOf(t))
function toggle(t: Task) {
  const next = new Set(done.value), key = idOf(t)
  next.has(key) ? next.delete(key) : next.add(key)
  done.value = next
  emit('toggle', t, next.has(key))
}
</script>

<template>
  <ul data-tasks class="px-3" :class="ground && 'pb-2'">
    <li v-for="t in items" :key="idOf(t)" class="flex items-center gap-3" :class="[t.sub ? 'h-14' : 'h-11', !ground && '[&+&>:last-child]:border-t [&+&>:last-child]:border-outline-gray-1']">
      <!-- The label makes the target 32px. -->
      <label class="-m-2 grid shrink-0 cursor-pointer place-items-center p-2">
        <Checkbox size="md" :model-value="isDone(t)" :aria-label="t.title" @update:model-value="toggle(t)" />
      </label>
      <div class="flex min-w-0 flex-1 items-center gap-3 self-stretch">
      <span class="min-w-0 flex-1">
        <span class="block truncate text-base transition-colors" :class="isDone(t) ? 'text-ink-gray-5 line-through' : 'text-ink-gray-9'">{{ t.title }}</span>
        <span v-if="t.sub" class="mt-1 block truncate text-sm text-ink-gray-5">{{ t.sub }}</span>
      </span>
      <Priority v-if="t.priority" data-priority :label="t.priority" class="w-5 shrink-0" icon-only />
      <span v-if="t.due" class="w-16 shrink-0 text-end text-base tabular-nums" :class="t.late && !isDone(t) ? 'text-ink-red-6' : 'text-ink-gray-6'">{{ day(t.due) }}</span>
      <span v-if="t.person || t.company" data-who class="flex w-32 shrink-0 items-center gap-2 max-sm:w-auto"><Mark :person="t.person" :company="t.company" size="sm" /><span class="truncate text-base text-ink-gray-7 max-sm:hidden">{{ t.person ?? t.company }}</span></span>
      </div>
    </li>
  </ul>
</template>
