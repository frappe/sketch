<script setup lang="ts">
/** "Created by": one person or everyone, each with a photo and how many they have. The feed's and the organisation's filter. */
import { computed } from 'vue'
import { Avatar, Combobox } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'
import type { PublicOwner } from '../types'

const props = defineProps<{ owners: PublicOwner[]; disabled?: boolean }>()
/** The picked username, or null for everyone. */
const picked = defineModel<string | null>({ required: true })

/**
 * "Everyone" is a real option, picked while nobody is. The button shows a pick's `label`, so this one's label is
 * "Created by" and the list draws its `listLabel`; the Combobox's one `placeholder` is left to the search box. The
 * search matches `label`. The value cannot be a username, which is `[a-z0-9-]`.
 */
const ANYONE = '__anyone__'
const value = computed<string>({
  get: () => picked.value ?? ANYONE,
  set: (one) => (picked.value = one === ANYONE ? null : one),
})

const options = computed(() => [
  { label: 'Created by', listLabel: 'Everyone', value: ANYONE },
  ...props.owners.map((one) => ({
    label: one.full_name,
    value: one.username,
    username: one.username,
    image: one.user_image,
    count: one.count,
  })),
])
</script>

<template>
  <!-- While nobody is picked the button reads "Created by" in the muted grey of a prompt. -->
  <Combobox
    v-model="value"
    :disabled="disabled"
    class="w-full sm:w-52"
    :class="picked ? '' : '!text-ink-gray-4'"
    :options="options"
    placeholder="Search people"
    :size="phone ? 'lg' : 'sm'"
    trigger="button"
  >
    <template #item-prefix="{ item }">
      <Avatar v-if="item.username" :image="item.image" :label="item.label" size="sm" />
    </template>
    <!--
      The list grows to its longest name, so a long one is cut here or the list runs off a phone.

      "Everyone" has no avatar, and its words start where the avatars do. frappe-ui still draws its prefix box,
      empty, and the row's 8px gap after it, so `-ml-2` takes that gap back. Only the list draws this slot; the
      button shows its pick's label on its own.
    -->
    <template #item-label="{ item }">
      <span class="block max-w-60 truncate leading-tighter" :class="item.username ? '' : '-ml-2'" :title="item.listLabel ?? item.label">
        {{ item.listLabel ?? item.label }}
      </span>
    </template>
    <template #item-suffix="{ item }">
      <span v-if="item.count" class="text-xs tabular-nums text-ink-gray-5">{{ item.count }}</span>
    </template>
  </Combobox>
</template>
