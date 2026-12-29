<script setup lang="ts">
// The account in a top bar: the face opens the theme and Log out.
import { Button, Dropdown } from 'frappe-ui'
import Mark from './Mark.vue'
import { useAccountMenu } from './theme'
defineProps<{ name: string }>()
const menu = useAccountMenu()
</script>

<template>
  <Dropdown :options="menu" align="end"><Button variant="ghost" class="!rounded-full !p-0" :label="`Account: ${name}`"><template #icon><Mark :person="name" class="!size-7" /></template></Button></Dropdown>
</template>
