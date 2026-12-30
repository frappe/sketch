<script setup lang="ts">
// The sidebar on a phone: every page, then a row for each group. A group opens inside the sheet, with a way back, so the
// sheet stays short however many it holds. A page's title opens it, and so does holding the current tab.
import { computed, ref, watch } from 'vue'
import { BottomSheet, Button } from 'frappe-ui'
import { SHEET_ROW, type NavGroup, type NavItem } from './nav'
import SheetIcon from './SheetIcon.vue'
const props = defineProps<{ pages: NavItem[]; groups: NavGroup[]; isActive: (item: NavItem) => boolean }>()
const open = defineModel<boolean>('open')
const inside = ref<string>()
const group = computed(() => props.groups.find((g) => g.label === inside.value))
// The sheet is over half the screen even with a few pages, so the last row is not at the very bottom. A group keeps the
// menu's height, so the sheet does not jump on the way in and back.
const list = ref<HTMLElement>()
const height = ref(0)
watch(open, (now) => {
  if (!now) return
  inside.value = undefined
  height.value = 0
})
function enter(label: string) {
  height.value = list.value?.offsetHeight ?? 0
  inside.value = label
}
</script>

<template>
  <BottomSheet v-model:open="open" :title="group?.label ?? 'Menu'">
    <!-- On the title's line, at the start of the sheet. -->
    <Button v-if="group" variant="ghost" size="md" icon="lucide-chevron-left" label="Back to menu" class="!absolute start-3 top-[1.96875rem]" @click="inside = undefined" />
    <Transition mode="out-in" enter-active-class="transition duration-150 ease-out motion-reduce:transition-none" :enter-from-class="group ? 'translate-x-4 opacity-0' : '-translate-x-4 opacity-0'" leave-active-class="transition duration-75" leave-to-class="opacity-0">
      <nav ref="list" :key="inside" class="min-h-[50dvh] px-2 pb-4" :style="height ? { minHeight: `${height}px` } : undefined">
        <RouterLink v-for="n in group?.items ?? pages" :key="n.to + n.label" :to="n.to" :aria-current="isActive(n) ? 'page' : undefined" :class="[SHEET_ROW, isActive(n) && 'bg-surface-gray-2 text-ink-gray-9']" @click="open = false">
          <SheetIcon :item="n" /><span class="truncate">{{ n.label }}</span><span class="ms-auto tabular-nums text-ink-gray-5">{{ n.count }}</span>
        </RouterLink>
        <template v-if="!group">
          <button v-for="g in groups" :key="g.label" type="button" :class="SHEET_ROW" @click="enter(g.label)">
            <SheetIcon :item="{ icon: 'lucide-folder' }" /><span class="truncate">{{ g.label }}</span>
            <span class="ms-auto flex items-center gap-2 tabular-nums text-ink-gray-5">{{ g.items.length }}<span class="lucide-chevron-right size-4 text-ink-gray-8" aria-hidden="true" /></span>
          </button>
        </template>
      </nav>
    </Transition>
  </BottomSheet>
</template>
