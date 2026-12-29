<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

// The contents list of the frappe-ui docs (Docs/OnThisPage.vue): a hairline rail with a bar on the
// section being read. Beside the text when there is room for it, a row of links above it otherwise.
// `target` is the section a link asked for, which stays marked until the reader scrolls: near the end of the page a
// short section cannot reach the top.
const props = defineProps<{ sections: { id: string; label: string }[]; target: string }>()
const emit = defineEmits<{ pick: [id: string] }>()
const route = useRoute()
const current = ref(props.sections[0].id)
const list = ref<HTMLElement>()
const bar = ref({ top: 0, height: 0 })

function marked() {
  const found = props.sections.filter((s) => document.getElementById(s.id))
  if (found.some((s) => s.id === props.target)) return props.target
  const atEnd = window.scrollY > 0 && window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4
  const passed = found.filter((s) => document.getElementById(s.id)!.getBoundingClientRect().top < 160)
  return (atEnd ? found.at(-1) : passed.at(-1))?.id ?? props.sections[0].id
}
function mark() {
  current.value = marked()
}
function moveBar() {
  const link = list.value?.querySelector<HTMLElement>('[aria-current]')
  if (!link) return
  bar.value = { top: link.offsetTop, height: link.offsetHeight }
  // On a phone the links are one row that scrolls: keep the marked one in the middle.
  list.value!.scrollTo({ left: link.offsetLeft - (list.value!.clientWidth - link.offsetWidth) / 2 })
}
// `check` reports this line, so the agent learns why a link goes nowhere.
function nameMissing() {
  const missing = props.sections.filter((s) => !document.getElementById(s.id)).map((s) => s.id)
  if (missing.length) console.error(`<PageLayout> lists sections with no element of that id on the page: ${missing.join(', ')}`)
}

watch(() => props.target, (id) => id && mark())
watch(current, () => nextTick(moveBar))
// The styles arrive after the page mounts, and a resized window turns the row into a list.
const settle = new ResizeObserver(() => {
  mark()
  moveBar()
})
onMounted(() => {
  nameMissing()
  window.addEventListener('scroll', mark, { passive: true })
  settle.observe(list.value!)
})
onBeforeUnmount(() => {
  settle.disconnect()
  window.removeEventListener('scroll', mark)
})
</script>

<template>
  <nav
    aria-label="On this page"
    class="z-10 bg-surface-base max-[1159px]:sticky max-[1159px]:top-0 max-[1159px]:-mx-5 max-[1159px]:border-b max-[1159px]:border-outline-gray-1 max-[1159px]:px-5 min-[1160px]:sticky min-[1160px]:top-16 min-[1160px]:self-start"
  >
    <!-- The row ends before the owner's Share button (runtime/shell/ShareButton.vue); 20px of its room is the row's own edge. -->
    <div ref="list" class="relative flex max-[1159px]:mr-[calc(max(20px,var(--sketch-share-room,0px))-20px)] max-[1159px]:gap-5 max-[1159px]:overflow-x-auto min-[1160px]:flex-col">
      <span
        class="absolute left-0 w-0.5 -translate-x-[0.5px] rounded-full bg-surface-gray-7 transition-all duration-200 ease-out motion-reduce:transition-none max-[1159px]:hidden"
        :style="{ top: `${bar.top}px`, height: `${bar.height}px` }"
        aria-hidden="true"
      />
      <span class="whitespace-nowrap pb-2 text-base-medium text-ink-gray-9 max-[1159px]:hidden">On this page</span>
      <RouterLink
        v-for="s in sections"
        :key="s.id"
        :to="{ query: route.query, hash: `#${s.id}` }"
        class="flex shrink-0 items-center whitespace-nowrap text-base max-[1159px]:h-11 min-[1160px]:h-8 min-[1160px]:border-l min-[1160px]:border-outline-gray-2 min-[1160px]:pl-4"
        :class="current === s.id ? 'text-ink-gray-9' : 'text-ink-gray-6 hover:text-ink-gray-9'"
        :aria-current="current === s.id ? 'location' : undefined"
        @click="emit('pick', s.id)"
      >
        {{ s.label }}
      </RouterLink>
    </div>
  </nav>
</template>
