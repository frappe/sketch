<script setup lang="ts">
/** Who can open a card's prototype: "Private", the organisation's domain, or "Link". Nothing when it is public. */
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import { levelBadge } from '../access'
import type { Prototype } from '../types'

const props = defineProps<{ prototype: Pick<Prototype, 'access' | 'access_domain'> }>()

const badge = computed(() => levelBadge(props.prototype))
</script>

<template>
  <!-- A long domain is cut, so it never takes the name's room. -->
  <Badge v-if="badge" class="max-w-[45%] shrink-0" size="sm" theme="gray" :title="badge.label">
    <template #prefix><span class="size-3 shrink-0" :class="badge.icon" aria-hidden="true" /></template>
    <span class="truncate">{{ badge.label }}</span>
  </Badge>
</template>
