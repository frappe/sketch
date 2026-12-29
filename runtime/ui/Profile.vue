<script setup lang="ts">
// The last tab on a phone: who is signed in, the theme, and what stands at the foot of the sidebar on a computer.
import { computed } from 'vue'
import { Avatar, Badge, Dropdown, PageHeader } from 'frappe-ui'
import { List, ListCell, ListRow } from 'frappe-ui/list'
import { photo } from 'sketch:people'
import type { NavItem } from './nav'
import { useTheme } from './theme'
defineProps<{ user: { name: string; sub?: string }; items: NavItem[] }>()
const { themes, now } = useTheme()
const options = computed(() => themes.value.map(({ label, icon, onClick }) => ({ label, icon, onClick })))
</script>

<template>
  <PageHeader><h1 class="text-lg-medium text-ink-gray-9">Profile</h1></PageHeader>
  <div class="min-h-0 flex-1 space-y-4 overflow-y-auto px-3 pt-8 pb-12">
    <div class="flex flex-col items-center pb-2 text-center">
      <Avatar :label="user.name" :image="photo(user.name)" size="3xl" class="!size-20" />
      <p class="mt-4 text-2xl-semibold text-ink-gray-9">{{ user.name }}</p>
      <p v-if="user.sub" class="mt-1.5 text-base text-ink-gray-6">{{ user.sub }}</p>
    </div>
    <div class="overflow-hidden rounded-6 bg-surface-gray-1">
      <List divider="inset" class="list-gap-3 list-row-px-3.5" :row-height="48">
        <ListRow class="relative">
          <ListCell><span :class="now.icon" class="size-5 text-ink-gray-6" aria-hidden="true" /></ListCell>
          <ListCell><span class="truncate text-base-medium text-ink-gray-8">Appearance</span></ListCell>
          <ListCell>
            <!-- The button covers its row, so a tap anywhere opens the menu. -->
            <Dropdown :options="options" align="end">
              <button type="button" :aria-label="`Appearance: ${now.label}`" class="flex items-center gap-1 text-base text-ink-gray-7 after:absolute after:inset-0">{{ now.label }}<span class="lucide-chevron-down size-4" aria-hidden="true" /></button>
            </Dropdown>
          </ListCell>
        </ListRow>
        <ListRow v-for="n in items" :key="n.to" :route="n.to">
          <ListCell><span :class="n.icon ?? 'lucide-circle'" class="size-5 text-ink-gray-6" aria-hidden="true" /></ListCell>
          <ListCell><span class="truncate text-base-medium text-ink-gray-8">{{ n.label }}</span></ListCell>
          <ListCell><span class="flex items-center justify-end gap-2 text-ink-gray-8"><Badge v-if="n.count !== undefined" :label="String(n.count)" /><span class="lucide-chevron-right size-4" aria-hidden="true" /></span></ListCell>
        </ListRow>
      </List>
    </div>
    <button type="button" class="flex h-12 w-full items-center gap-3 rounded-6 bg-surface-red-1 px-3.5 text-base-medium text-ink-red-8 active:bg-surface-red-2"><span class="lucide-log-out size-5" aria-hidden="true" />Log out</button>
  </div>
</template>
