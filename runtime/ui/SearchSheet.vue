<script setup lang="ts">
// Search on a phone: a sheet, like the menu. Its height is fixed, so the field stays above the keyboard and the sheet
// does not jump as results come and go.
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { BottomSheet, Button, TextInput } from 'frappe-ui'
import { SHEET_ROW, type NavGroup } from './nav'
import SheetIcon from './SheetIcon.vue'
const props = defineProps<{ groups: NavGroup[] }>()
const open = defineModel<boolean>('open')
const router = useRouter()
const query = ref('')
const field = ref<HTMLElement>()
const focus = () => field.value?.querySelector('input')?.focus()
const found = computed(() => {
  const words = query.value.trim().toLowerCase()
  return props.groups.map((g) => ({ ...g, items: g.items.filter((n) => n.label.toLowerCase().includes(words)) })).filter((g) => g.items.length)
})
// The sheet takes the focus as it opens. Search is for typing, so the field takes it from there.
watch(field, (el) => { if (el) requestAnimationFrame(focus) })
watch(open, (now) => { if (now) query.value = '' })
function clear() {
  query.value = ''
  focus()
}
function goToFirst() {
  const item = found.value[0]?.items[0]
  if (!item || !query.value.trim()) return
  open.value = false
  router.push(item.to)
}
</script>

<template>
  <BottomSheet v-model:open="open" aria-label="Search">
    <div class="h-[calc(90dvh-2rem)]">
      <div ref="field" class="sticky top-0 z-10 bg-surface-base px-3 pt-1 pb-3">
        <TextInput v-model="query" size="lg" role="searchbox" placeholder="Search" aria-label="Search" enterkeyhint="go" @keydown.enter="goToFirst">
          <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
          <template v-if="query" #suffix><Button variant="ghost" size="sm" icon="lucide-x" label="Clear" class="-me-1.5" @click="clear" /></template>
        </TextInput>
      </div>
      <div class="px-2 pb-6">
        <section v-for="(g, i) in found" :key="g.label" :class="i && 'mt-4'">
          <h3 class="px-3 py-2 text-base text-ink-gray-5">{{ g.label }}</h3>
          <RouterLink v-for="n in g.items" :key="n.to + n.label" :to="n.to" :class="SHEET_ROW" @click="open = false"><SheetIcon :item="{ icon: 'lucide-arrow-right', ...n }" /><span class="truncate">{{ n.label }}</span></RouterLink>
        </section>
        <p v-if="!found.length" class="pt-10 text-center text-base text-ink-gray-5">No matches for “{{ query.trim() }}”</p>
      </div>
    </div>
  </BottomSheet>
</template>
